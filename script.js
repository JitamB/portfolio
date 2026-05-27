function getBasePath() {
    if (typeof window.basePath !== 'undefined') {
        return window.basePath;
    }
    return './';
}

function loadComponent(elementId, componentPath) {
    const basePath = getBasePath();
    const fetchPath = basePath + componentPath;
    
    fetch(fetchPath)
        .then(response => {
            if (!response.ok) throw new Error(`Failed to load ${fetchPath}`);
            return response.text();
        })
        .then(data => {
            const element = document.getElementById(elementId);
            if (element) {
                element.innerHTML = data;
                
                // Adjust links if we are in a subdirectory
                if (basePath !== './') {
                    const links = element.querySelectorAll('a');
                    links.forEach(link => {
                        const href = link.getAttribute('href');
                        if (href && !href.startsWith('http') && !href.startsWith('mailto:') && !href.startsWith('tel:')) {
                            if (href.startsWith('#')) {
                                link.setAttribute('href', basePath + 'index.html' + href);
                            } else {
                                const cleanHref = href.startsWith('./') ? href.slice(2) : href;
                                link.setAttribute('href', basePath + cleanHref);
                            }
                        }
                    });
                }
                
                // Re-initialize hamburger if this was the nav component
                if (elementId === 'nav-placeholder') {
                    const hamburger = document.getElementById('hamburger');
                    const navLinks = document.getElementById('navbar-links');
                    if (hamburger && navLinks) {
                        const navItems = navLinks.querySelectorAll('a');
                        hamburger.addEventListener('click', () => {
                            navLinks.classList.toggle('nav-active');
                            hamburger.classList.toggle('toggle');
                        });
                        navItems.forEach(item => {
                            item.addEventListener('click', () => {
                                if (navLinks.classList.contains('nav-active')) {
                                    navLinks.classList.remove('nav-active');
                                    hamburger.classList.remove('toggle');
                                }
                            });
                        });
                    }
                }
            }
        })
        .catch(error => console.error(error));
}

document.addEventListener("DOMContentLoaded", () => {
    loadComponent('nav-placeholder', 'components/nav.html');
    loadComponent('footer-placeholder', 'components/footer.html');
});