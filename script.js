/**
 * Vlad Tarko Website - Interactive Scripts
 */

document.addEventListener('DOMContentLoaded', function() {
    // Theme selection and persistence
    const root = document.documentElement;
    const themeSelect = document.getElementById('theme-select');
    const defaultTheme = 'midnight';
    const availableThemes = ['midnight', 'obsidian', 'dracula', 'monokai', 'nord', 'gruvbox', 'catppuccin', 'terminal', 'blueprint', 'paper', 'swiss', 'cyberpunk', 'clippings', 'bordeaux'];

    function applyTheme(theme) {
        const nextTheme = availableThemes.includes(theme) ? theme : defaultTheme;
        root.setAttribute('data-theme', nextTheme);
        if (themeSelect) {
            themeSelect.value = nextTheme;
        }
        return nextTheme;
    }

    function readSavedTheme() {
        try {
            return localStorage.getItem('tarko-theme');
        } catch (error) {
            return null;
        }
    }

    function syncTheme() {
        applyTheme(readSavedTheme() || root.getAttribute('data-theme'));
    }

    syncTheme();

    if (themeSelect) {
        themeSelect.addEventListener('change', function() {
            const selectedTheme = applyTheme(this.value);
            try {
                localStorage.setItem('tarko-theme', selectedTheme);
            } catch (error) {}
        });
    }

    // Browsers restore pages and form values from the back/forward cache
    // without re-running DOMContentLoaded, so re-sync whenever a page is
    // shown again, and mirror changes made in another tab.
    window.addEventListener('pageshow', function() {
        requestAnimationFrame(syncTheme);
    });
    window.addEventListener('storage', function(event) {
        if (event.key === 'tarko-theme') {
            syncTheme();
        }
    });

    // Mobile menu toggle
    const navToggle = document.getElementById('nav-toggle');
    const navMenu = document.getElementById('nav-menu');
    
    if (navToggle && navMenu) {
        navToggle.addEventListener('click', function() {
            navToggle.classList.toggle('active');
            navMenu.classList.toggle('active');
        });

        // Close menu when clicking a link
        const navLinks = navMenu.querySelectorAll('.nav-link');
        navLinks.forEach(link => {
            link.addEventListener('click', function() {
                navToggle.classList.remove('active');
                navMenu.classList.remove('active');
            });
        });
    }

    // Active nav link highlighting on scroll
    const sections = document.querySelectorAll('section[id]');
    const navLinks = document.querySelectorAll('.nav-link');

    function updateActiveNav() {
        let current = '';
        const scrollPos = window.scrollY + 100;

        sections.forEach(section => {
            const sectionTop = section.offsetTop;
            const sectionHeight = section.offsetHeight;
            if (scrollPos >= sectionTop && scrollPos < sectionTop + sectionHeight) {
                current = section.getAttribute('id');
            }
        });

        navLinks.forEach(link => {
            link.classList.remove('active');
            if (link.getAttribute('href') === '#' + current) {
                link.classList.add('active');
            }
        });
    }

    window.addEventListener('scroll', updateActiveNav);
    updateActiveNav();

    // Publication filters
    const filterBtns = document.querySelectorAll('.filter-btn');
    const pubItems = document.querySelectorAll('.pub-item');

    filterBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            // Update active button
            filterBtns.forEach(b => b.classList.remove('active'));
            this.classList.add('active');

            const filter = this.getAttribute('data-filter');

            pubItems.forEach(item => {
                const type = item.getAttribute('data-type');
                if (filter === 'all' || type === filter) {
                    item.style.display = 'grid';
                    item.classList.add('fade-in');
                    setTimeout(() => item.classList.remove('fade-in'), 500);
                } else {
                    item.style.display = 'none';
                }
            });

            // Hide empty category headers
            const categories = document.querySelectorAll('.pub-category');
            categories.forEach(cat => {
                let nextEl = cat.nextElementSibling;
                let hasVisible = false;
                while (nextEl && !nextEl.classList.contains('pub-category')) {
                    if (nextEl.classList.contains('pub-item') && nextEl.style.display !== 'none') {
                        hasVisible = true;
                    }
                    nextEl = nextEl.nextElementSibling;
                }
                cat.style.display = (filter === 'all' || hasVisible) ? 'block' : 'none';
            });
        });
    });

    // Smooth scroll for anchor links (polyfill for Safari)
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function(e) {
            const href = this.getAttribute('href');
            if (href === '#') return;
            
            e.preventDefault();
            const target = document.querySelector(href);
            if (target) {
                const offsetTop = target.offsetTop - 70;
                window.scrollTo({
                    top: offsetTop,
                    behavior: 'smooth'
                });
            }
        });
    });

    // Navbar background on scroll
    const navbar = document.getElementById('navbar');
    window.addEventListener('scroll', function() {
        if (window.scrollY > 50) {
            navbar.style.boxShadow = '0 1px 3px rgba(0,0,0,0.1)';
        } else {
            navbar.style.boxShadow = 'none';
        }
    });
});
