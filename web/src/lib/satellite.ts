/**
 * satellite.js entry shim — re-exports only the pure-JS API we use.
 *
 * The package root (`satellite.js`) re-exports `dist/wasm/index.js`, whose
 * runtimes use import maps (`#wasm-*`) and top-level await that bundlers
 * cannot statically include. Importing the concrete dist modules keeps the
 * SGP4 path fully tree-shakeable and WASM-free.
 */

export { propagate, gstime } from "../../node_modules/satellite.js/dist/propagation.js";
export { twoline2satrec } from "../../node_modules/satellite.js/dist/io.js";
export {
  eciToEcf,
  ecfToEci,
  eciToGeodetic,
  geodeticToEcf,
  ecfToLookAngles,
  radiansToDegrees,
  degreesToRadians,
} from "../../node_modules/satellite.js/dist/transforms.js";

export type { SatRec } from "../../node_modules/satellite.js/dist/propagation/SatRec.js";
export type { EciVec3, Kilometer } from "../../node_modules/satellite.js/dist/common-types.js";
