// Feature-Sliced Design (docs/development.md): app → pages → widgets → features →
// entities → shared. Layers import only downwards; slices of the same layer never import each
// other; cross-slice imports go through the slice's index.ts.
const LAYERS = ["app", "pages", "widgets", "features", "entities", "shared"];

const upwardRules = LAYERS.map((layer, index) => ({
  name: `no-upward-from-${layer}`,
  severity: "error",
  comment: `${layer} may only import layers below it`,
  from: { path: `^src/${layer}/` },
  to: { path: `^src/(${LAYERS.slice(0, index + 1).filter((l) => l !== layer).join("|") || "__none__"})/` },
}));

const sameLayerRules = ["pages", "widgets", "features", "entities"].map((layer) => ({
  name: `no-cross-slice-${layer}`,
  severity: "error",
  comment: `slices of ${layer} must not import each other`,
  from: { path: `^src/${layer}/([^/]+)/` },
  to: { path: `^src/${layer}/([^/]+)/`, pathNot: `^src/${layer}/$1/` },
}));

module.exports = {
  forbidden: [
    ...upwardRules,
    ...sameLayerRules,
    {
      name: "public-api-only",
      severity: "error",
      comment: "import another slice through its index.ts (files inside the same slice are free)",
      from: { path: "^src/([a-z-]+)/([^/]+)/" },
      to: {
        path: "^src/(pages|widgets|features|entities)/[^/]+/.+",
        pathNot: ["^src/(pages|widgets|features|entities)/[^/]+/index\\.ts$", "^src/$1/$2/"],
      },
    },
    {
      name: "public-api-only-from-app",
      severity: "error",
      comment: "the app layer imports slices through their index.ts",
      from: { path: "^src/app/" },
      to: {
        path: "^src/(pages|widgets|features|entities)/[^/]+/.+",
        pathNot: ["^src/(pages|widgets|features|entities)/[^/]+/index\\.ts$"],
      },
    },
    { name: "no-circular", severity: "error", from: {}, to: { circular: true } },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsConfig: { fileName: "tsconfig.json" },
    exclude: { path: "schema\\.d\\.ts$" },
  },
};
