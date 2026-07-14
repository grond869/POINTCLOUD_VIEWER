const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const distDir = path.join(root, "node_modules", "maplibre-gl-lidar", "dist");
const pkgFile = path.join(root, "package.json");

const fileName = fs.readdirSync(distDir).find(f => /^LidarLayerAdapter-.*\.js$/.test(f));
if (!fileName) throw new Error("LidarLayerAdapter dist file not found.");

const lib = path.join(distDir, fileName);
let js = fs.readFileSync(lib, "utf8");
let changed = false;

function replaceOnce(search, replacement, label) {
  if (js.includes(replacement)) return;
  if (!js.includes(search)) {
    console.warn("SKIP:", label, "pattern not found or already modified.");
    return;
  }
  js = js.replace(search, replacement);
  changed = true;
  console.log("PATCH:", label);
}

replaceOnce(
`      onHover: options.onHover
    };`,
`      onHover: options.onHover,
      onClick: options.onClick
    };`,
"PointCloudManager options onClick"
);

if (!js.includes("const handleClick = (info2) =>")) {
  replaceOnce(
`      const elevationKey = elevationRange ? \`\${elevationRange[0]}-\${elevationRange[1]}\` : "none";`,
`      const handleClick = (info2) => {
        if (!this._options.onClick) return false;
        if (info2.index >= 0 && info2.picked && info2.index < originalIndices.length) {
          const originalIndex = originalIndices[info2.index];
          const pointInfo = {
            index: originalIndex,
            longitude: coordinateOrigin[0] + chunkPositions[info2.index * 3],
            latitude: coordinateOrigin[1] + chunkPositions[info2.index * 3 + 1],
            elevation: chunkPositions[info2.index * 3 + 2],
            x: info2.x,
            y: info2.y
          };
          this._options.onClick(pointInfo);
          return true;
        }
        this._options.onClick(null);
        return false;
      };
      const elevationKey = elevationRange ? \`\${elevationRange[0]}-\${elevationRange[1]}\` : "none";`,
"PointCloudLayer handleClick"
  );
}

replaceOnce(
`        onHover: this._options.pickable ? handleHover : void 0,
        autoHighlight: this._options.pickable,`,
`        onHover: this._options.pickable ? handleHover : void 0,
        onClick: this._options.pickable ? handleClick : void 0,
        autoHighlight: this._options.pickable,`,
"PointCloudLayer onClick wire"
);

replaceOnce(
`      onHover: (info2) => this._handlePointHover(info2)
    });`,
`      onHover: (info2) => this._handlePointHover(info2),
      onClick: (info2) => {
        if (info2 && this._state.pickable && typeof window !== "undefined") {
          window.dispatchEvent(new CustomEvent("maplibre-gl-lidar:pointclick", { detail: info2 }));
        }
      }
    });`,
"LidarControl pointclick event"
);

const required = [
  "onClick: options.onClick",
  "const handleClick = (info2) =>",
  "onClick: this._options.pickable ? handleClick : void 0",
  "maplibre-gl-lidar:pointclick"
];

const missing = required.filter(x => !js.includes(x));
if (missing.length) {
  throw new Error("Patch incomplete. Missing: " + missing.join(", "));
}

if (changed) {
  fs.writeFileSync(lib, js, "utf8");
  console.log("maplibre-gl-lidar onClick patch applied:", fileName);
} else {
  console.log("maplibre-gl-lidar onClick patch already present:", fileName);
}

const pkg = JSON.parse(fs.readFileSync(pkgFile, "utf8"));
pkg.scripts = pkg.scripts || {};

const cmd = "node ./scripts/patch-maplibre-lidar-onclick.cjs";
const oldPs = /powershell .*patch-maplibre-lidar-onclick\.ps1/i;

if (!pkg.scripts.postinstall || oldPs.test(pkg.scripts.postinstall)) {
  pkg.scripts.postinstall = cmd;
} else if (!pkg.scripts.postinstall.includes("patch-maplibre-lidar-onclick.cjs")) {
  pkg.scripts.postinstall = pkg.scripts.postinstall + " && " + cmd;
}

fs.writeFileSync(pkgFile, JSON.stringify(pkg, null, 2) + "\n", "utf8");
console.log("package.json postinstall configured.");

const viteCache = path.join(root, "node_modules", ".vite");
if (fs.existsSync(viteCache)) {
  fs.rmSync(viteCache, { recursive: true, force: true });
  console.log("Vite cache cleared.");
}
