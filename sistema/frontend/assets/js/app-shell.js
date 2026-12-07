(function () {
    const user = window.SIGDEI_API.requireAuth();
    if (!user) return;

    const frames = Array.from(document.querySelectorAll('.content-frame'));
    let activeFrame = frames[0];
    let pendingFrame = null;
    const workspace = document.querySelector('.shell-workspace');
    const sidebarToggle = document.getElementById('sidebar-toggle');
    const links = Array.from(document.querySelectorAll('#shell-menu a'));
    const title = document.getElementById('shell-title');

    function updateShellUser(u) {
        document.getElementById('shell-user-name').textContent = u.nome || 'Usuário';
        document.getElementById('shell-user-role').textContent = u.nivel_acesso || '';
        document.getElementById('shell-user-avatar').textContent = (u.nome || 'U').charAt(0).toUpperCase();
        const isSecOrGestor = ['Secretário', 'Gestor'].includes(u.nivel_acesso);
        document.getElementById('shell-menu-usuarios').style.display = isSecOrGestor ? 'block' : 'none';
        document.getElementById('shell-menu-assistente').style.display = isSecOrGestor ? 'block' : 'none';
        document.getElementById('shell-menu-cruzados').style.display = isSecOrGestor ? 'block' : 'none';
    }
    updateShellUser(user);

    // Sincroniza estado real do usuário com o backend PostgreSQL
    window.SIGDEI_API.apiFetch('/usuarios/me/')
        .then((res) => (res.ok ? res.json() : null))
        .then((freshUser) => {
            if (!freshUser) return;
            window.SIGDEI_API.saveSession({ user: freshUser });
            if (freshUser.primeiro_acesso) {
                window.location.replace('primeiro-acesso.html');
                return;
            }
            updateShellUser(freshUser);
        })
        .catch(() => {});

    function setSidebarCollapsed(collapsed) {
        document.body.classList.toggle('sidebar-collapsed', collapsed);
        sidebarToggle.setAttribute('aria-expanded', String(!collapsed));
        sidebarToggle.setAttribute('aria-label', collapsed ? 'Expandir menu lateral' : 'Recolher menu lateral');
        sidebarToggle.setAttribute('title', collapsed ? 'Expandir menu lateral' : 'Recolher menu lateral');
        localStorage.setItem('sigdei_sidebar_collapsed', String(collapsed));
    }
    setSidebarCollapsed(localStorage.getItem('sigdei_sidebar_collapsed') === 'true');
    sidebarToggle.addEventListener('click', () => setSidebarCollapsed(!document.body.classList.contains('sidebar-collapsed')));

    function viewUrl(href) { return `${href}${href.includes('?') ? '&' : '?'}embedded=1`; }
    function selectLink(href) {
        links.forEach(link => link.classList.toggle('active', link.getAttribute('href') === href));
        const active = links.find(link => link.getAttribute('href') === href);
        title.textContent = active ? active.dataset.title : 'SIGDEI';
    }
    function navigate(href, updateHistory = true) {
        selectLink(href);
        if (pendingFrame) return;
        pendingFrame = frames.find(frame => frame !== activeFrame);
        workspace.classList.add('is-loading');
        pendingFrame.classList.add('is-loading');
        pendingFrame.src = viewUrl(href);
        if (updateHistory) history.pushState({ href }, '', `dashboard.html?view=${encodeURIComponent(href)}`);
    }
    links.forEach(link => link.addEventListener('click', event => { event.preventDefault(); navigate(link.getAttribute('href')); }));
    document.getElementById('shell-logout').addEventListener('click', () => window.SIGDEI_API.logout(false));
    window.addEventListener('popstate', event => navigate((event.state && event.state.href) || 'dashboard-content.html', false));

    function prepareFrame(frame) {
        const doc = frame.contentDocument;
        if (!doc) return;
        doc.body.classList.add('embedded-view');
        doc.querySelectorAll('.sidebar .nav-link').forEach(link => {
            link.addEventListener('click', event => {
                const href = link.getAttribute('href');
                if (!href || href === '#') return;
                event.preventDefault();
                navigate(href);
            });
        });
    }

    frames.forEach(frame => frame.addEventListener('load', () => {
        prepareFrame(frame);
        if (frame !== pendingFrame) return;
        requestAnimationFrame(() => {
            frame.classList.remove('is-loading');
            frame.classList.add('is-active');
            activeFrame.classList.remove('is-active');
            const previousFrame = activeFrame;
            activeFrame = frame;
            pendingFrame = null;
            setTimeout(() => {
                previousFrame.src = 'about:blank';
                workspace.classList.remove('is-loading');
            }, 220);
        });
    }));

    const initial = new URLSearchParams(window.location.search).get('view') || 'dashboard-content.html';
    if (initial !== 'dashboard-content.html') navigate(initial, false);
})();
