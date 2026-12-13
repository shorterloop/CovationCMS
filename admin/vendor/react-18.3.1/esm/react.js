// "react" as an ES module, over the React 18.3.1 UMD build (../react.production.min.js), which must be loaded first.
// For ES module builds that import from "react" (admin/vendor/koenig-lexical-2.5.2). See ../SOURCE.txt.
const R = window.React;
if (!R) throw new Error('React is not loaded');
export default R;
export const { Children, Component, Fragment, Profiler, PureComponent, StrictMode, Suspense, __SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED,
  act, cloneElement, createContext, createElement, createFactory, createRef, forwardRef, isValidElement, lazy, memo, startTransition, unstable_act,
  useCallback, useContext, useDebugValue, useDeferredValue, useEffect, useId, useImperativeHandle, useInsertionEffect, useLayoutEffect, useMemo,
  useReducer, useRef, useState, useSyncExternalStore, useTransition, version } = R;
