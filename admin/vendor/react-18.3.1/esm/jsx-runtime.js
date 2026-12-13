// "react/jsx-runtime" as an ES module. The UMD build has no jsx(): an element made with createElement is the same
// element (type, key, ref and props, children included), so jsx(type, props, key) passes the key in with the props.
import React from './react.js';
export const Fragment = React.Fragment;
export function jsx(type, props, key) {
  if (key === undefined) return React.createElement(type, props);
  return React.createElement(type, { ...props, key });
}
export const jsxs = jsx;
export const jsxDEV = jsx;
