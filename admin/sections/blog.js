// Blog, Resources and Glossary: three admin screens on one model (features/blog.py).
import { listView } from '../blog/list.js';

const ICONS = {
  blog: '<path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16v4Z"/><path d="M13.5 6.5l4 4"/>',
  resources: '<path d="M4 5a2 2 0 0 1 2-2h5l2 3h5a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5Z"/><path d="M9 13h6M12 10v6"/>',
  glossary: '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3V4Z"/><path d="M5 17a3 3 0 0 1 3-3h11M9 8h6"/>',
};

export default [
  { id: 'blog', label: 'Blog', icon: ICONS.blog, group: 'Content', order: 10, perm: 'site.view', view: (main, ctx) => listView(main, ctx, 'posts') },
  { id: 'resources', label: 'Resources', icon: ICONS.resources, group: 'Content', order: 12, perm: 'site.view', view: (main, ctx) => listView(main, ctx, 'resources') },
  { id: 'glossary', label: 'Glossary', icon: ICONS.glossary, group: 'Content', order: 14, perm: 'site.view', view: (main, ctx) => listView(main, ctx, 'glossary') },
];
