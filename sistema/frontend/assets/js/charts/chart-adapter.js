(function (global) {
  "use strict";

  class ChartLibraryAdapter {
    constructor() {
      this._instances = new Map();
    }

    render(canvasId, config) {
      this.destroy(canvasId);
      const canvas = document.getElementById(canvasId);
      if (!canvas || typeof global.Chart !== "function") return null;
      const ctx = canvas.getContext("2d");
      const instance = new global.Chart(ctx, config);
      this._instances.set(canvasId, instance);
      return instance;
    }

    destroy(canvasId) {
      const existing = this._instances.get(canvasId);
      if (existing && typeof existing.destroy === "function") {
        existing.destroy();
      }
      this._instances.delete(canvasId);
    }

    destroyAll() {
      Array.from(this._instances.keys()).forEach((id) => this.destroy(id));
    }
  }

  global.SIGDEI_CHART_ADAPTER = new ChartLibraryAdapter();
})(window);
