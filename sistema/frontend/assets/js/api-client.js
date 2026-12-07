(function (global) {
    function resolveApiBaseUrl() {
        const override = localStorage.getItem('sigdei_api_url');
        if (override) return override.replace(/\/+$/, '');
        const protocol = window.location.protocol === 'https:' ? 'https:' : 'http:';
        const host = window.location.hostname || '127.0.0.1';
        const port = window.location.port === '8000' || !window.location.port ? window.location.port : '8000';
        if (protocol === 'https:' && !port) {
            return `${protocol}//${host}/api/v1`;
        }
        return `${protocol}//${host}:${port || '8000'}/api/v1`;
    }

    const API_URL = resolveApiBaseUrl();

    function getAccessToken() {
        return localStorage.getItem('jwt_token');
    }

    function getRefreshToken() {
        return localStorage.getItem('refresh_token');
    }

    function getUser() {
        try {
            return JSON.parse(localStorage.getItem('user') || 'null');
        } catch (_err) {
            return null;
        }
    }

    function saveSession(data) {
        if (data.access) localStorage.setItem('jwt_token', data.access);
        if (data.refresh) localStorage.setItem('refresh_token', data.refresh);
        if (data.user) localStorage.setItem('user', JSON.stringify(data.user));
    }

    function clearSession() {
        localStorage.removeItem('jwt_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
    }

    function redirectToLogin() {
        clearSession();
        const target = window.top || window;
        target.location.replace('index.html');
    }

    async function refreshSessionTokens() {
        const refresh = getRefreshToken();
        if (!refresh) return false;
        try {
            const response = await fetch(`${API_URL}/token/refresh/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ refresh }),
            });
            if (!response.ok) return false;
            const data = await response.json();
            saveSession(data);
            return true;
        } catch (_err) {
            return false;
        }
    }

    async function apiFetch(path, options = {}, retryOn401 = true) {
        const headers = new Headers(options.headers || {});
        if (!headers.has('Content-Type') && options.body && typeof options.body === 'string') {
            headers.set('Content-Type', 'application/json');
        }
        const token = getAccessToken();
        if (token && !headers.has('Authorization')) {
            headers.set('Authorization', `Bearer ${token}`);
        }

        const response = await fetch(`${API_URL}${path}`, { ...options, headers });

        if (response.status === 401 && retryOn401 && getRefreshToken()) {
            const refreshed = await refreshSessionTokens();
            if (refreshed) {
                headers.set('Authorization', `Bearer ${getAccessToken()}`);
                return fetch(`${API_URL}${path}`, { ...options, headers });
            }
            redirectToLogin();
            return response;
        }

        if (response.status === 401) {
            redirectToLogin();
        }
        return response;
    }

    async function logout(todasSessoes = false) {
        const token = getAccessToken();
        const refresh = getRefreshToken();
        try {
            if (token) {
                await fetch(`${API_URL}/logout/`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${token}`,
                    },
                    body: JSON.stringify({ refresh, todas_sessoes: todasSessoes }),
                });
            }
        } catch (_err) {
            // Limpa sessão local mesmo se o servidor não responder
        } finally {
            redirectToLogin();
        }
    }

    function formatError(data, fallback = 'Erro inesperado.') {
        if (!data) return fallback;
        if (typeof data.error === 'string') return data.error;
        if (typeof data.erro === 'string') return data.erro;
        if (typeof data.detail === 'string') return data.detail;
        const msgs = [];
        const collect = (obj) => {
            if (!obj || typeof obj !== 'object') return;
            Object.keys(obj).forEach((key) => {
                const val = obj[key];
                if (Array.isArray(val)) msgs.push(val.join(' '));
                else if (typeof val === 'string') msgs.push(val);
                else if (val && typeof val === 'object') collect(val);
            });
        };
        collect(data);
        return msgs.join(' ') || fallback;
    }

    function requireAuth({ allowFirstAccess = false, allowedRoles = null } = {}) {
        const token = getAccessToken();
        const user = getUser();
        if (!token || !user) {
            redirectToLogin();
            return null;
        }
        if (!allowFirstAccess && user.primeiro_acesso) {
            (window.top || window).location.replace('primeiro-acesso.html');
            return null;
        }
        if (Array.isArray(allowedRoles) && !allowedRoles.includes(user.nivel_acesso)) {
            (window.top || window).location.replace('dashboard.html');
            return null;
        }
        return user;
    }

    async function request(path, options = {}) {
        const resp = await apiFetch(path, options);
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) {
            const err = new Error(formatError(data, `Erro HTTP ${resp.status}`));
            err.status = resp.status;
            err.data = data;
            throw err;
        }
        return data;
    }

    global.SIGDEI_API = {
        API_URL,
        getAccessToken,
        getRefreshToken,
        getUser,
        saveSession,
        clearSession,
        redirectToLogin,
        apiFetch,
        request,
        logout,
        formatError,
        requireAuth,
    };
})(window);
