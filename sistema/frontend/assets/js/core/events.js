(function (global) {
  "use strict";

  class FrontendEventBus {
    constructor() {
      this._listeners = new Map();
    }

    subscribe(eventName, handler) {
      if (!this._listeners.has(eventName)) {
        this._listeners.set(eventName, new Set());
      }
      this._listeners.get(eventName).add(handler);
      return () => this.unsubscribe(eventName, handler);
    }

    unsubscribe(eventName, handler) {
      const bucket = this._listeners.get(eventName);
      if (bucket) bucket.delete(handler);
    }

    emit(eventName, payload) {
      const bucket = this._listeners.get(eventName);
      if (!bucket) return;
      Array.from(bucket).forEach((handler) => {
        try {
          handler(payload);
        } catch (err) {
          console.error(`Erro no observador de ${eventName}:`, err);
        }
      });
    }
  }

  global.SIGDEI_EVENTS = new FrontendEventBus();
})(window);
