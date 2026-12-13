// "react-dom/client" as an ES module: createRoot and hydrateRoot are on the UMD global too.
import D from './react-dom.js';
export const { createRoot, hydrateRoot } = D;
export default { createRoot, hydrateRoot };
