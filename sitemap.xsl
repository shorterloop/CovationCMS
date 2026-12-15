<?xml version="1.0" encoding="UTF-8"?>
<!-- Written by Covation Labs CMS: shows sitemap.xml as a table in a browser. Search engines read the XML and ignore this. -->
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:s="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:image="http://www.google.com/schemas/sitemap-image/1.1" xmlns:xhtml="http://www.w3.org/1999/xhtml">
<xsl:output method="html" encoding="UTF-8" indent="yes"/>
<xsl:template match="/">
<html lang="en"><head><meta charset="utf-8"/><meta name="robots" content="noindex"/><title>Sitemap</title>
<style>body{font:15px/1.5 system-ui,sans-serif;margin:32px;color:#1d2330}h1{font-size:22px;margin:0 0 4px}p{color:#5b6372;margin:0 0 20px}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #e3e6ec;vertical-align:top}
th{font-size:13px;color:#5b6372;font-weight:600}a{color:#2b4bb9;text-decoration:none}a:hover{text-decoration:underline}.n{white-space:nowrap;color:#5b6372}</style></head>
<body><h1>Sitemap</h1>
<xsl:choose>
<xsl:when test="s:sitemapindex">
<p><xsl:value-of select="count(s:sitemapindex/s:sitemap)"/> sitemaps. This file is for search engines; it is shown here as a table.</p>
<table><tr><th>Sitemap</th><th>Last change</th></tr>
<xsl:for-each select="s:sitemapindex/s:sitemap"><tr><td><a href="{s:loc}"><xsl:value-of select="s:loc"/></a></td><td class="n"><xsl:value-of select="substring(s:lastmod,1,10)"/></td></tr></xsl:for-each>
</table></xsl:when>
<xsl:otherwise>
<p><xsl:value-of select="count(s:urlset/s:url)"/> pages. This file is for search engines; it is shown here as a table.</p>
<table><tr><th>Page</th><th>Pictures</th><th>Languages</th><th>Last change</th></tr>
<xsl:for-each select="s:urlset/s:url"><tr><td><a href="{s:loc}"><xsl:value-of select="s:loc"/></a></td>
<td class="n"><xsl:value-of select="count(image:image)"/></td><td class="n"><xsl:value-of select="count(xhtml:link)"/></td>
<td class="n"><xsl:value-of select="substring(s:lastmod,1,10)"/></td></tr></xsl:for-each>
</table></xsl:otherwise></xsl:choose></body></html>
</xsl:template></xsl:stylesheet>
