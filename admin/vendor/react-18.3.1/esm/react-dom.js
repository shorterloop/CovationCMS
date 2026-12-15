// "react-dom" as an ES module, over the React DOM 18.3.1 UMD build (../react-dom.production.min.js), which must be loaded first.
const D = window.ReactDOM;
if (!D) throw new Error('ReactDOM is not loaded');
export default D;
export const { __SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED, createPortal, createRoot, findDOMNode, flushSync, hydrate, hydrateRoot, render,
  unmountComponentAtNode, unstable_batchedUpdates, unstable_renderSubtreeIntoContainer, version } = D;
