"""AWS S3 + CloudFront through the AWS APIs, signed here with Signature Version 4 (no AWS CLI, no SDK).
Provider contract: features/_deploy_http.py.

Connect: an access key ID and secret access key (saved encrypted) and the region for the buckets.
Every CMS environment gets a private S3 bucket ('<base>' for production, '<base>-<env id>' for the others). Its CloudFront
distribution (Origin Access Control, so the bucket stays private; a CloudFront Function for clean addresses; 404.html
as the not-found page) is made by the first deploy() of that environment, never before: nothing is public until then.
Deploy: list the bucket, upload what changed (MD5 against the ETag), delete what went, then invalidate the changed paths.
Custom domain: an ACM certificate in us-east-1 validated by DNS; once issued, the domain and certificate go on the distribution.
"""
import base64
import datetime
import hashlib
import hmac
import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from features import _hostkit as kit
from features._deploy_http import UA, DeployError

CF = '2020-05-31'
CF_NS = f'http://cloudfront.amazonaws.com/doc/{CF}/'
S3_NS = 'http://s3.amazonaws.com/doc/2006-03-01/'
CACHING_OPTIMIZED = '658327ea-f89d-4fab-a63d-7e88639e58f6'     # AWS's managed cache policy (honours Cache-Control)
EMPTY = hashlib.sha256(b'').hexdigest()
MARK = 'Covation Labs CMS: '                                    # distribution comments: how we find ours again

POLICY = {
    'Version': '2012-10-17',
    'Statement': [
        {'Sid': 'Buckets', 'Effect': 'Allow',
         'Action': ['s3:CreateBucket', 's3:ListBucket', 's3:GetBucketLocation', 's3:PutBucketPolicy', 's3:PutBucketPublicAccessBlock',
                    's3:PutBucketOwnershipControls', 's3:GetObject', 's3:PutObject', 's3:DeleteObject'],
         'Resource': ['arn:aws:s3:::YOUR-SITE-NAME*', 'arn:aws:s3:::YOUR-SITE-NAME*/*']},
        {'Sid': 'CloudFront', 'Effect': 'Allow',
         'Action': ['cloudfront:CreateDistribution', 'cloudfront:GetDistribution', 'cloudfront:GetDistributionConfig',
                    'cloudfront:UpdateDistribution', 'cloudfront:ListDistributions', 'cloudfront:CreateInvalidation',
                    'cloudfront:CreateOriginAccessControl', 'cloudfront:ListOriginAccessControls', 'cloudfront:CreateFunction',
                    'cloudfront:DescribeFunction', 'cloudfront:PublishFunction', 'cloudfront:ListFunctions'],
         'Resource': '*'},
        {'Sid': 'Certificates', 'Effect': 'Allow',
         'Action': ['acm:RequestCertificate', 'acm:DescribeCertificate', 'acm:ListCertificates'], 'Resource': '*'},
    ],
}

PROVIDER = {
    'id': 'aws',
    'name': 'AWS S3 + CloudFront',
    'short': 'Files in a private S3 bucket per environment, served worldwide by CloudFront.',
    'fields': [
        {'key': 'accessKeyId', 'label': 'Access key ID', 'secret': False, 'required': True, 'placeholder': 'AKIA…',
         'help': 'In the AWS console, open IAM › Users, create a user for the CMS, attach a policy with exactly the permissions '
                 'below (replace YOUR-SITE-NAME with the name for the buckets), then Security credentials › Create access key. '
                 'The policy: ' + json.dumps(POLICY)},
        {'key': 'secretAccessKey', 'label': 'Secret access key', 'secret': True, 'required': True,
         'help': 'Shown once when you create the access key. Saved encrypted, never shown again.'},
        {'key': 'region', 'label': 'Region for the buckets', 'secret': False, 'required': True, 'placeholder': 'eu-west-1',
         'help': 'Where the files are kept, like us-east-1 or eu-west-1. CloudFront serves them worldwide either way.'},
        {'key': 'project', 'label': 'Name for the buckets', 'secret': False, 'required': False,
         'help': 'Production gets this name, other environments get it followed by their name (my-site-qa). Bucket names are '
                 'shared by everyone on AWS, so pick one nobody has. Leave empty to use the site\'s name.'},
    ],
    'docs': 'https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_access-keys.html',
    'domains': True,
}

CLEAN_URLS_JS = r"""function handler(event) {
  var r = event.request, u = r.uri, q = event.request.querystring, qs = [];
  for (var k in q) { if (q[k].multiValue) { q[k].multiValue.forEach(function (v) { qs.push(k + '=' + v.value); }); } else { qs.push(k + (q[k].value ? '=' + q[k].value : '')); } }
  var tail = qs.length ? '?' + qs.join('&') : '';
  function go(to) { return { statusCode: 301, statusDescription: 'Moved Permanently', headers: { location: { value: to + tail }, 'cache-control': { value: 'public, max-age=3600' } } }; }
  if (u.endsWith('/')) { r.uri = u + 'index.html'; return r; }
  var last = u.substring(u.lastIndexOf('/') + 1);
  if (/\.html?$/.test(last)) {
    var stem = u.replace(/\.html?$/, '');
    if (stem.endsWith('/index')) { stem = stem.substring(0, stem.length - 5); }
    return go(stem.endsWith('/') ? stem : stem + '/');
  }
  if (last.indexOf('.') === -1) { return go(u + '/'); }
  return r;
}
"""


# ---------------------------------------------------------------- Signature Version 4

def _hmac(key, msg):
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def signing_key(secret, date, region, service):
    return _hmac(_hmac(_hmac(_hmac(('AWS4' + secret).encode(), date), region), service), 'aws4_request')


def _q(s):
    return urllib.parse.quote(str(s), safe='-_.~')


def canonical_query(query):
    pairs = urllib.parse.parse_qsl(query, keep_blank_values=True) if isinstance(query, str) else list(query)
    return '&'.join(f'{_q(k)}={_q(v)}' for k, v in sorted((str(k), str(v)) for k, v in pairs))


def sign(method, url, headers, payload_hash, key_id, secret, region, service, amz_date):
    """headers: the request's headers (must hold host and x-amz-date). Returns the Authorization header value.
    The URL's path must already be URI-encoded (as it is sent)."""
    u = urllib.parse.urlsplit(url)
    path = u.path or '/'
    if service != 's3':                                       # every service but S3 encodes the path a second time
        path = urllib.parse.quote(path, safe='/~')
    h = {k.lower().strip(): ' '.join(str(v).split()) for k, v in headers.items()}
    names = sorted(h)
    creq = '\n'.join([method, path, canonical_query(u.query), ''.join(f'{n}:{h[n]}\n' for n in names), ';'.join(names), payload_hash])
    scope = f'{amz_date[:8]}/{region}/{service}/aws4_request'
    sts = '\n'.join(['AWS4-HMAC-SHA256', amz_date, scope, hashlib.sha256(creq.encode()).hexdigest()])
    sig = hmac.new(signing_key(secret, amz_date[:8], region, service), sts.encode(), hashlib.sha256).hexdigest()
    return f'AWS4-HMAC-SHA256 Credential={key_id}/{scope}, SignedHeaders={";".join(names)}, Signature={sig}'


# ---------------------------------------------------------------- calls

def _endpoint(conn, service, region, path, bucket=None):
    if conn.get('_base'):
        b = conn['_base'].rstrip('/')
        return f'{b}/{service}' + (f'/{bucket}' if bucket else '') + path
    if service == 's3':
        return f'https://{bucket}.s3.{region}.amazonaws.com{path}' if bucket else f'https://s3.{region}.amazonaws.com{path}'
    host = {'cloudfront': 'cloudfront.amazonaws.com', 'sts': 'sts.amazonaws.com', 'acm': 'acm.us-east-1.amazonaws.com'}[service]
    return f'https://{host}{path}'


def _strip(tag):
    return tag.rsplit('}', 1)[-1]


def _xml(data):
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise DeployError('AWS sent an answer that could not be read.')
    for el in root.iter():
        el.tag = _strip(el.tag)
    return root


def _aws_error(status, data):
    code = msg = ''
    try:
        if data.strip().startswith(b'{'):
            j = json.loads(data)
            code, msg = str(j.get('__type', '')).rsplit('#', 1)[-1], j.get('message') or j.get('Message') or ''
        else:
            root = _xml(data)
            code, msg = root.findtext('.//Code') or '', root.findtext('.//Message') or ''
    except Exception:
        pass
    words = {'InvalidAccessKeyId': 'AWS does not know that access key ID.', 'SignatureDoesNotMatch': 'The secret access key is wrong.',
             'AccessDenied': 'The access key is missing a permission this needs (see the policy in the help).',
             'AccessDeniedException': 'The access key is missing a permission this needs (see the policy in the help).',
             'BucketAlreadyExists': 'Someone else on AWS already has a bucket with this name. Set another name for the buckets.',
             'ExpiredToken': 'The access key has expired.', 'SlowDown': 'AWS asked us to slow down.',
             'Throttling': 'AWS asked us to slow down.', 'ThrottlingException': 'AWS asked us to slow down.'}
    base = words.get(code) or (f'AWS answered {status}.' if not msg else '')
    return (f'{base} ({code}: {msg[:250]})' if base and (code or msg) else base or f'{code}: {msg[:300]}').strip(), code


def call(conn, service, method, path, *, bucket=None, body=b'', headers=None, query=None, region=None, ok=(200, 201, 202, 204),
         retries=4, want_headers=False):
    """One signed call. path is the URI-encoded path; query a dict. Returns the body bytes (and headers with want_headers)."""
    key_id, secret = (conn.get('accessKeyId') or '').strip(), (conn.get('secretAccessKey') or '').strip()
    if not key_id or not secret:
        raise DeployError('Enter the access key ID and the secret access key.')
    region = region or ('us-east-1' if service in ('cloudfront', 'sts', 'acm') else _region(conn))
    url = _endpoint(conn, service, region, path, bucket)
    if query:
        url += '?' + '&'.join(f'{_q(k)}={_q(v)}' if v is not None else _q(k) for k, v in query.items())
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode()
    body = body or b''
    payload_hash = hashlib.sha256(body).hexdigest()
    last = None
    for attempt in range(retries + 1):
        amz_date = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        h = {'Host': urllib.parse.urlsplit(url).netloc, 'X-Amz-Date': amz_date, **(headers or {})}
        if service == 's3':
            h['X-Amz-Content-Sha256'] = payload_hash
        h['Authorization'] = sign(method, url, h, payload_hash, key_id, secret, region, service, amz_date)
        h['User-Agent'] = UA
        req = urllib.request.Request(url, data=body if method in ('PUT', 'POST') else None, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
                return (data, dict(r.headers)) if want_headers else data
        except urllib.error.HTTPError as e:
            data = e.read()[:4000]
            if e.code in ok:
                return (data, dict(e.headers)) if want_headers else data
            msg, code = _aws_error(e.code, data)
            last = DeployError(msg, e.code, retry=e.code == 429 or e.code >= 500 or code in ('SlowDown', 'Throttling', 'ThrottlingException'))
            last.code = code
            if not last.retry or attempt == retries:
                raise last
            wait = e.headers.get('Retry-After') if e.headers else None
            delay = float(wait) if wait and wait.replace('.', '', 1).isdigit() else min(30, 1.5 * 2 ** attempt)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = DeployError(f'Could not reach AWS ({type(e).__name__}).', retry=True)
            last.code = ''
            if attempt == retries:
                raise last
            delay = min(30, 1.5 * 2 ** attempt)
        time.sleep(delay * (0.75 + random.random() / 2))
    raise last


def _acm(conn, action, body):
    data = call(conn, 'acm', 'POST', '/', body=body, headers={'Content-Type': 'application/x-amz-json-1.1',
                                                           'X-Amz-Target': f'CertificateManager.{action}'})
    return json.loads(data) if data.strip() else {}


def _region(conn):
    r = (conn.get('region') or '').strip()
    if not r or not all(c.isalnum() or c == '-' for c in r):
        raise DeployError('Enter the region for the buckets, like us-east-1 or eu-west-1.')
    return r


def _el(tag, *children, text=None):
    e = ET.Element(tag)
    if text is not None:
        e.text = str(text)
    for c in children:
        e.append(c)
    return e


def _items(tag, item_tag, values):
    """CloudFront's <Tag><Quantity>n</Quantity><Items>...</Items></Tag>."""
    values = list(values)
    e = _el(tag, _el('Quantity', text=len(values)))
    if values:
        e.append(_el('Items', *[v if isinstance(v, ET.Element) else _el(item_tag, text=v) for v in values]))
    return e


def _tostr(root, ns=CF_NS):
    root.set('xmlns', ns)
    return b'<?xml version="1.0" encoding="UTF-8"?>' + ET.tostring(root)


# ---------------------------------------------------------------- the contract

def check(conn):
    try:
        data = call(conn, 'sts', 'POST', '/', body=b'Action=GetCallerIdentity&Version=2011-06-15',
                    headers={'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8'})
        arn = _xml(data).findtext('.//Arn') or ''
        _region(conn)
        return {'ok': True, 'account': arn, 'error': ''}
    except DeployError as e:
        return {'ok': False, 'account': '', 'error': str(e)}


def _bucket_name(conn, env):
    name = kit.target_name(conn, env, 63)
    if len(name) < 3:
        name = (name + '-site')[:63]
    return name


def ensure_target(conn, env):
    """Find or create the environment's private bucket. No distribution yet: nothing is public before deploy()."""
    region = _region(conn)
    bucket = _bucket_name(conn, env)
    try:
        call(conn, 's3', 'HEAD', '/', bucket=bucket, region=region)
    except DeployError as e:
        if e.status == 403:
            raise DeployError(f'The bucket "{bucket}" belongs to another AWS account, or the key cannot list it. '
                              'Set another name for the buckets, or check the policy.', 403)
        if e.status == 301:
            raise DeployError(f'The bucket "{bucket}" is in another region. Set the region it is in, or another name.', 301)
        if e.status != 404:
            raise
        body = b'' if region == 'us-east-1' else _tostr(_el('CreateBucketConfiguration', _el('LocationConstraint', text=region)), S3_NS)
        try:
            call(conn, 's3', 'PUT', '/', bucket=bucket, region=region, body=body)
        except DeployError as e2:
            if getattr(e2, 'code', '') != 'BucketAlreadyOwnedByYou':
                raise
    block = _el('PublicAccessBlockConfiguration', *[_el(k, text='true') for k in
                ('BlockPublicAcls', 'IgnorePublicAcls', 'BlockPublicPolicy', 'RestrictPublicBuckets')])
    call(conn, 's3', 'PUT', '/', bucket=bucket, region=region, query={'publicAccessBlock': ''}, body=_tostr(block, S3_NS),
         headers=_md5h(_tostr(block, S3_NS)))
    own = _el('OwnershipControls', _el('Rule', _el('ObjectOwnership', text='BucketOwnerEnforced')))
    call(conn, 's3', 'PUT', '/', bucket=bucket, region=region, query={'ownershipControls': ''}, body=_tostr(own, S3_NS),
         headers=_md5h(_tostr(own, S3_NS)))
    out = {'id': bucket, 'name': bucket, 'bucket': bucket, 'region': region, 'url': ''}
    dist = _find_distribution(conn, bucket)
    if dist:
        out.update(distribution=dist['id'], url='https://' + dist['domain'], cloudfront=dist['domain'])
    return out


def _md5h(body):
    return {'Content-MD5': base64.b64encode(hashlib.md5(body).digest()).decode()}


def _find_distribution(conn, bucket):
    marker = ''
    while True:
        root = _xml(call(conn, 'cloudfront', 'GET', f'/{CF}/distribution', query={'Marker': marker} if marker else None))
        for d in root.iter('DistributionSummary'):
            if (d.findtext('Comment') or '') == MARK + bucket:
                return {'id': d.findtext('Id'), 'domain': d.findtext('DomainName'), 'arn': d.findtext('ARN')}
        if (root.findtext('IsTruncated') or '').lower() != 'true':
            return None
        marker = root.findtext('NextMarker') or ''
        if not marker:
            return None


def _oac(conn, bucket):
    name = (bucket + '-oac')[:64]
    marker = ''
    while True:
        root = _xml(call(conn, 'cloudfront', 'GET', f'/{CF}/origin-access-control', query={'Marker': marker} if marker else None))
        for o in root.iter('OriginAccessControlSummary'):
            if o.findtext('Name') == name:
                return o.findtext('Id')
        marker = root.findtext('NextMarker') or ''
        if (root.findtext('IsTruncated') or '').lower() != 'true' or not marker:
            break
    cfg = _el('OriginAccessControlConfig', _el('Name', text=name), _el('Description', text=MARK + bucket),
              _el('SigningProtocol', text='sigv4'), _el('SigningBehavior', text='always'), _el('OriginAccessControlOriginType', text='s3'))
    return _xml(call(conn, 'cloudfront', 'POST', f'/{CF}/origin-access-control', body=_tostr(cfg))).findtext('.//Id')


def _function(conn, bucket):
    """The CloudFront Function that turns /about into /about/ and /about/ into /about/index.html. Returns its ARN."""
    name = kit.slug(bucket + '-clean-urls', 64)
    try:
        data, h = call(conn, 'cloudfront', 'GET', f'/{CF}/function/{name}/describe', query={'Stage': 'LIVE'}, want_headers=True)
        return _xml(data).findtext('.//FunctionARN')
    except DeployError as e:
        if e.status != 404:
            raise
    try:
        data, h = call(conn, 'cloudfront', 'GET', f'/{CF}/function/{name}/describe', query={'Stage': 'DEVELOPMENT'}, want_headers=True)
    except DeployError as e:
        if e.status != 404:
            raise
        req = _el('CreateFunctionRequest', _el('Name', text=name),
                  _el('FunctionConfig', _el('Comment', text=MARK + 'clean addresses'), _el('Runtime', text='cloudfront-js-2.0')),
                  _el('FunctionCode', text=base64.b64encode(CLEAN_URLS_JS.encode()).decode()))
        data, h = call(conn, 'cloudfront', 'POST', f'/{CF}/function', body=_tostr(req), want_headers=True)
    etag = {k.lower(): v for k, v in h.items()}.get('etag', '')
    data = call(conn, 'cloudfront', 'POST', f'/{CF}/function/{name}/publish', headers={'If-Match': etag})
    return _xml(data).findtext('.//FunctionARN')


def _create_distribution(conn, target):
    bucket, region = target['bucket'], target['region']
    oac, fn = _oac(conn, bucket), _function(conn, bucket)
    origin = _el('Origin', _el('Id', text='s3-site'), _el('DomainName', text=f'{bucket}.s3.{region}.amazonaws.com'),
                 _el('OriginPath', text=''), _items('CustomHeaders', '', []),
                 _el('S3OriginConfig', _el('OriginAccessIdentity', text='')), _el('OriginAccessControlId', text=oac))
    methods = _items('AllowedMethods', 'Method', ['GET', 'HEAD'])
    methods.append(_items('CachedMethods', 'Method', ['GET', 'HEAD']))
    behaviour = _el('DefaultCacheBehavior', _el('TargetOriginId', text='s3-site'), _el('ViewerProtocolPolicy', text='redirect-to-https'),
                    methods, _el('Compress', text='true'), _el('CachePolicyId', text=CACHING_OPTIMIZED),
                    _items('FunctionAssociations', '', [_el('FunctionAssociation', _el('FunctionARN', text=fn), _el('EventType', text='viewer-request'))]))
    errors = _items('CustomErrorResponses', '', [
        _el('CustomErrorResponse', _el('ErrorCode', text=code), _el('ResponsePagePath', text='/404.html'),
            _el('ResponseCode', text='404'), _el('ErrorCachingMinTTL', text='60')) for code in (403, 404)])
    cfg = _el('DistributionConfig', _el('CallerReference', text=MARK + bucket), _items('Aliases', 'CNAME', []),
              _el('DefaultRootObject', text='index.html'), _items('Origins', '', [origin]), behaviour, errors,
              _el('Comment', text=MARK + bucket), _el('PriceClass', text='PriceClass_100'), _el('Enabled', text='true'),
              _el('ViewerCertificate', _el('CloudFrontDefaultCertificate', text='true')), _el('HttpVersion', text='http2and3'),
              _el('IsIPV6Enabled', text='true'))
    root = _xml(call(conn, 'cloudfront', 'POST', f'/{CF}/distribution', body=_tostr(cfg)))
    dist = {'id': root.findtext('Id'), 'domain': root.findtext('DomainName'), 'arn': root.findtext('ARN')}
    _bucket_policy(conn, target, dist)
    return dist


def _bucket_policy(conn, target, dist):
    arn = dist.get('arn') or ''
    policy = {'Version': '2012-10-17', 'Statement': [{
        'Sid': 'CloudFrontReadsTheSite', 'Effect': 'Allow', 'Principal': {'Service': 'cloudfront.amazonaws.com'},
        'Action': 's3:GetObject', 'Resource': f'arn:aws:s3:::{target["bucket"]}/*',
        'Condition': {'StringEquals': {'AWS:SourceArn': arn}}}]}
    call(conn, 's3', 'PUT', '/', bucket=target['bucket'], region=target['region'], query={'policy': ''}, body=json.dumps(policy).encode())


def _list(conn, target):
    out, token = {}, ''
    while True:
        q = {'list-type': '2', 'max-keys': '1000', **({'continuation-token': token} if token else {})}
        root = _xml(call(conn, 's3', 'GET', '/', bucket=target['bucket'], region=target['region'], query=q))
        for c in root.iter('Contents'):
            out[c.findtext('Key')] = (c.findtext('ETag') or '').strip('"')
        token = root.findtext('NextContinuationToken') or ''
        if (root.findtext('IsTruncated') or '').lower() != 'true' or not token:
            return out


def _key_path(key):
    return '/' + urllib.parse.quote(key, safe='/-_.~')


def _paths_for(key):
    """The addresses people use for a file: about/index.html is /about/ (and /about/index.html)."""
    p = '/' + key
    if key == 'index.html':
        return ['/', '/index.html']
    if key.endswith('/index.html'):
        return [p[:-len('index.html')], p]
    return [p]


def deploy(conn, target, env, files, progress):
    if not target.get('bucket'):
        raise DeployError('This environment has no bucket yet.')
    progress('Checking what changed', 0, len(files))
    remote = _list(conn, target)
    changed = [f for f in files if remote.get(f.path) != f.md5]
    gone = sorted(set(remote) - {f.path for f in files})
    for i, f in enumerate(changed):
        progress('Uploading', i, len(changed))
        data = f.read()
        call(conn, 's3', 'PUT', _key_path(f.path), bucket=target['bucket'], region=target['region'], body=data,
             headers={'Content-Type': kit.content_type(f.path), 'Cache-Control': kit.cache_control(f.path),
                      'Content-MD5': base64.b64encode(hashlib.md5(data).digest()).decode()})
    for i in range(0, len(gone), 1000):
        progress('Removing deleted files', i, len(gone))
        body = _tostr(_el('Delete', _el('Quiet', text='true'), *[_el('Object', _el('Key', text=k)) for k in gone[i:i + 1000]]), S3_NS)
        root = _xml(call(conn, 's3', 'POST', '/', bucket=target['bucket'], region=target['region'], query={'delete': ''},
                         body=body, headers=_md5h(body)))
        errs = [e.findtext('Key') for e in root.iter('Error')]
        if errs:
            raise DeployError(f'{len(errs)} deleted files could not be removed from the bucket.')
    fresh = False
    if not target.get('distribution'):
        progress('Setting up CloudFront', 0, 1)
        dist = _find_distribution(conn, target['bucket']) or _create_distribution(conn, target)
        fresh = True
        target.update(distribution=dist['id'], url='https://' + dist['domain'], cloudfront=dist['domain'])
        if dist.get('arn'):
            _bucket_policy(conn, target, dist)
    invalidation = ''
    paths = sorted({p for f in changed for p in _paths_for(f.path)} | {p for k in gone for p in _paths_for(k)})
    if paths and not fresh and remote:
        progress('Clearing CloudFront\'s copy', 0, 1)
        items = ['/*'] if len(paths) > 100 else paths
        batch = _el('InvalidationBatch', _items('Paths', 'Path', [urllib.parse.quote(p, safe='/*-_.~') for p in items]),
                    _el('CallerReference', text=f'cms-{env["id"]}-{int(time.time() * 1000)}'))
        root = _xml(call(conn, 'cloudfront', 'POST', f'/{CF}/distribution/{target["distribution"]}/invalidation', body=_tostr(batch)))
        invalidation = root.findtext('.//Id') or ''
    return {'url': target['url'], 'id': invalidation or target['distribution'], 'uploaded': len(changed),
            'skipped': len(files) - len(changed), 'deleted': len(gone), 'distribution': target['distribution'],
            'cloudfront': target.get('cloudfront', ''),
            'target': _kept(target)}                     # deploy.py stores it: the next deploy skips the lookup


# ---------------------------------------------------------------- custom domains

def _cert(conn, domain, create):
    token = ''
    while True:
        r = _acm(conn, 'ListCertificates', {'CertificateStatuses': ['PENDING_VALIDATION', 'ISSUED'], 'MaxItems': 100,
                                             **({'NextToken': token} if token else {})})
        for c in r.get('CertificateSummaryList') or []:
            if c.get('DomainName') == domain:
                return c['CertificateArn']
        token = r.get('NextToken') or ''
        if not token:
            break
    if not create:
        return ''
    r = _acm(conn, 'RequestCertificate', {'DomainName': domain, 'ValidationMethod': 'DNS',
                                          'IdempotencyToken': hashlib.sha256(domain.encode()).hexdigest()[:32]})
    return r['CertificateArn']


def _dist_config(conn, dist_id):
    data, h = call(conn, 'cloudfront', 'GET', f'/{CF}/distribution/{dist_id}/config', want_headers=True)
    root = ET.fromstring(data)
    for el in root.iter():
        el.tag = _strip(el.tag)
    return root, {k.lower(): v for k, v in h.items()}.get('etag', '')


def _put_config(conn, dist_id, root, etag):
    call(conn, 'cloudfront', 'PUT', f'/{CF}/distribution/{dist_id}/config', body=_tostr(root), headers={'If-Match': etag})


def _set_aliases(root, aliases, cert_arn):
    old = root.find('Aliases')
    new = _items('Aliases', 'CNAME', sorted(aliases))
    root.insert(list(root).index(old), new)
    root.remove(old)
    vc = root.find('ViewerCertificate')
    for c in list(vc):
        vc.remove(c)
    if cert_arn:
        for k, v in (('ACMCertificateArn', cert_arn), ('SSLSupportMethod', 'sni-only'), ('MinimumProtocolVersion', 'TLSv1.2_2021')):
            vc.append(_el(k, text=v))
    else:
        vc.append(_el('CloudFrontDefaultCertificate', text='true'))


def _need_dist(conn, target):
    """The distribution made by the first deploy (found again by its comment when the saved target predates it)."""
    if not target.get('distribution'):
        dist = _find_distribution(conn, target['bucket'])
        if not dist:
            raise DeployError('Publish to this environment once first: its CloudFront distribution is made then. Then add the domain.')
        target.update(distribution=dist['id'], url='https://' + dist['domain'], cloudfront=dist['domain'])


def _domain_state(conn, target, domain, create):
    _need_dist(conn, target)
    arn = _cert(conn, domain, create)
    if not arn:
        return {'status': 'error', 'records': [], 'error': f'{domain} is not added to this environment yet.'}
    cert = _acm(conn, 'DescribeCertificate', {'CertificateArn': arn}).get('Certificate') or {}
    records = []
    for o in cert.get('DomainValidationOptions') or []:
        rr = o.get('ResourceRecord') or {}
        if rr.get('Name'):
            records.append({'type': rr.get('Type', 'CNAME'), 'name': rr['Name'].rstrip('.'), 'value': rr.get('Value', '').rstrip('.'),
                            'note': 'Proves to AWS that the domain is yours, so it can issue the HTTPS certificate. Keep it: '
                                    'AWS uses it to renew the certificate.'})
    cf = target.get('cloudfront') or ''
    apex = kit.apex_of(domain) == domain
    records.append({'type': 'ALIAS' if apex else 'CNAME', 'name': domain, 'value': cf,
                    'note': ('In Route 53: an A record with Alias on, pointing at this CloudFront distribution. Elsewhere: an ALIAS '
                             'or ANAME record, if your DNS provider has it.') if apex else 'Points the domain at CloudFront.'})
    status = cert.get('Status', '')
    if status in ('FAILED', 'VALIDATION_TIMED_OUT', 'REVOKED'):
        return {'status': 'error', 'records': records,
                'error': f'AWS could not issue the certificate ({cert.get("FailureReason") or status}). Remove the domain and add it again.'}
    if status != 'ISSUED':
        note = '' if len(records) > 1 else 'AWS is preparing the validation record. Check again in a minute.'
        return {'status': 'pending', 'records': records, 'error': note}
    root, etag = _dist_config(conn, target['distribution'])
    aliases = {c.text for c in root.iter('CNAME')}
    has_cert = (root.findtext('ViewerCertificate/ACMCertificateArn') or '') == arn
    if domain not in aliases or not has_cert:
        others = aliases - {domain}
        if others and not has_cert:
            raise DeployError('This distribution already serves another domain with its own certificate. Remove that domain first.')
        _set_aliases(root, aliases | {domain}, arn)
        _put_config(conn, target['distribution'], root, etag)
    return {'status': 'active', 'records': records, 'error': ''}


def attach_domain(conn, target, env, domain):
    return {**_domain_state(conn, target, _domain(domain), True), 'target': _kept(target)}


def domain_status(conn, target, env, domain):
    return {**_domain_state(conn, target, _domain(domain), False), 'target': _kept(target)}     # puts the domain on CloudFront once the certificate is issued


def _kept(target):
    """The distribution found or made here, for deploy.py to keep in the stored target (so no lookup next time)."""
    return {k: target[k] for k in ('distribution', 'url', 'cloudfront') if target.get(k)}


def detach_domain(conn, target, env, domain):
    domain = _domain(domain)
    if not target.get('distribution') and not _find_distribution(conn, target['bucket']):
        return
    _need_dist(conn, target)
    root, etag = _dist_config(conn, target['distribution'])
    aliases = {c.text for c in root.iter('CNAME')}
    if domain in aliases:
        rest = aliases - {domain}
        _set_aliases(root, rest, root.findtext('ViewerCertificate/ACMCertificateArn') if rest else '')
        _put_config(conn, target['distribution'], root, etag)


def _domain(domain):
    try:
        return kit.clean_domain(domain)
    except ValueError as e:
        raise DeployError(str(e))
