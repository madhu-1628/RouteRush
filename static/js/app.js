/* ═══════════════════════════════════════════════════════════════════════
   ROUTERUSH — Main JavaScript Application
   ═══════════════════════════════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {
    initParticleBackground();
    initNavbar();
    initParallax();
    initAnimations();
    autoRemoveFlash();
});

/* ═══════════════════════════════════════════════════════════════════════
   PARTICLE BACKGROUND ANIMATION (Canvas)
   Renders floating glowing particles with connecting lines + mouse
   interaction. Runs on every page for a premium living background.
   ═══════════════════════════════════════════════════════════════════════ */
function initParticleBackground() {
    const canvas = document.getElementById('particleCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');

    let width, height;
    let particles = [];
    let mouse = { x: -9999, y: -9999 };
    const PARTICLE_COUNT = 80;
    const CONNECT_DIST = 150;
    const MOUSE_RADIUS = 200;

    const COLORS = [
        'rgba(230, 57, 70, 0.6)',   // red
        'rgba(244, 162, 97, 0.5)',   // orange accent
        'rgba(233, 196, 106, 0.4)',  // gold
        'rgba(29, 53, 87, 0.5)',     // navy
        'rgba(255, 107, 107, 0.4)',  // pink-red
    ];

    function resize() {
        width = canvas.width = window.innerWidth;
        height = canvas.height = window.innerHeight;
    }

    class Particle {
        constructor() {
            this.reset();
        }
        reset() {
            this.x = Math.random() * width;
            this.y = Math.random() * height;
            this.vx = (Math.random() - 0.5) * 0.5;
            this.vy = (Math.random() - 0.5) * 0.5;
            this.radius = Math.random() * 2.5 + 0.5;
            this.color = COLORS[Math.floor(Math.random() * COLORS.length)];
            this.baseAlpha = Math.random() * 0.5 + 0.2;
            this.alpha = this.baseAlpha;
            this.pulseSpeed = Math.random() * 0.02 + 0.005;
            this.pulseOffset = Math.random() * Math.PI * 2;
        }
        update(time) {
            this.x += this.vx;
            this.y += this.vy;

            // Pulse glow
            this.alpha = this.baseAlpha + Math.sin(time * this.pulseSpeed + this.pulseOffset) * 0.15;

            // Mouse repulsion
            const dx = this.x - mouse.x;
            const dy = this.y - mouse.y;
            const dist = Math.sqrt(dx * dx + dy * dy);
            if (dist < MOUSE_RADIUS) {
                const force = (MOUSE_RADIUS - dist) / MOUSE_RADIUS;
                this.x += dx * force * 0.02;
                this.y += dy * force * 0.02;
            }

            // Wrap screen edges
            if (this.x < -10) this.x = width + 10;
            if (this.x > width + 10) this.x = -10;
            if (this.y < -10) this.y = height + 10;
            if (this.y > height + 10) this.y = -10;
        }
        draw() {
            ctx.beginPath();
            ctx.arc(this.x, this.y, this.radius, 0, Math.PI * 2);
            ctx.fillStyle = this.color.replace(/[\d.]+\)$/, this.alpha + ')');
            ctx.fill();

            // Glow effect for larger particles
            if (this.radius > 1.5) {
                ctx.beginPath();
                ctx.arc(this.x, this.y, this.radius * 3, 0, Math.PI * 2);
                const glow = ctx.createRadialGradient(this.x, this.y, 0, this.x, this.y, this.radius * 3);
                glow.addColorStop(0, this.color.replace(/[\d.]+\)$/, (this.alpha * 0.3) + ')'));
                glow.addColorStop(1, 'transparent');
                ctx.fillStyle = glow;
                ctx.fill();
            }
        }
    }

    function init() {
        resize();
        particles = [];
        for (let i = 0; i < PARTICLE_COUNT; i++) {
            particles.push(new Particle());
        }
    }

    function drawConnections() {
        for (let i = 0; i < particles.length; i++) {
            for (let j = i + 1; j < particles.length; j++) {
                const dx = particles[i].x - particles[j].x;
                const dy = particles[i].y - particles[j].y;
                const dist = Math.sqrt(dx * dx + dy * dy);
                if (dist < CONNECT_DIST) {
                    const alpha = (1 - dist / CONNECT_DIST) * 0.15;
                    ctx.beginPath();
                    ctx.moveTo(particles[i].x, particles[i].y);
                    ctx.lineTo(particles[j].x, particles[j].y);
                    ctx.strokeStyle = `rgba(230, 57, 70, ${alpha})`;
                    ctx.lineWidth = 0.5;
                    ctx.stroke();
                }
            }
        }
    }

    let animFrame;
    let time = 0;
    function animate() {
        ctx.clearRect(0, 0, width, height);
        time++;

        particles.forEach(p => {
            p.update(time);
            p.draw();
        });

        drawConnections();
        animFrame = requestAnimationFrame(animate);
    }

    // Mouse tracking
    window.addEventListener('mousemove', e => {
        mouse.x = e.clientX;
        mouse.y = e.clientY;
    });
    window.addEventListener('mouseleave', () => {
        mouse.x = -9999;
        mouse.y = -9999;
    });

    window.addEventListener('resize', () => {
        resize();
        // Re-distribute particles that ended up off-screen
        particles.forEach(p => {
            if (p.x > width || p.y > height) p.reset();
        });
    });

    init();
    animate();
}

/* ── Navbar Scroll Effect & Mobile Toggle ────────────────────────────── */
function initNavbar() {
    const navbar = document.getElementById('navbar');
    const toggle = document.getElementById('navToggle');
    const links  = document.getElementById('navLinks');

    // Shrink on scroll
    window.addEventListener('scroll', () => {
        if (window.scrollY > 50) {
            navbar.classList.add('scrolled');
        } else {
            navbar.classList.remove('scrolled');
        }
    });

    // Mobile toggle
    if (toggle && links) {
        toggle.addEventListener('click', () => {
            links.classList.toggle('active');
            // Animate hamburger → X
            const spans = toggle.querySelectorAll('span');
            if (links.classList.contains('active')) {
                spans[0].style.transform = 'rotate(45deg) translate(5px, 5px)';
                spans[1].style.opacity = '0';
                spans[2].style.transform = 'rotate(-45deg) translate(5px, -5px)';
            } else {
                spans[0].style.transform = '';
                spans[1].style.opacity = '';
                spans[2].style.transform = '';
            }
        });
    }
}

/* ── Parallax Scroll Effect ──────────────────────────────────────────── */
function initParallax() {
    const parallaxSections = document.querySelectorAll('[data-parallax]');
    if (parallaxSections.length === 0) return;

    function updateParallax() {
        parallaxSections.forEach(section => {
            const speed = parseFloat(section.dataset.parallax) || 0.2;
            const rect = section.getBoundingClientRect();
            const windowH = window.innerHeight;

            if (rect.top < windowH && rect.bottom > 0) {
                const progress = (windowH - rect.top) / (windowH + rect.height);
                const offset = (progress - 0.5) * 100 * speed;

                // Apply parallax to child elements with .parallax-bg class
                const bg = section.querySelector('.parallax-bg');
                if (bg) {
                    bg.style.transform = `translateY(${offset}px)`;
                }
            }
        });
    }

    window.addEventListener('scroll', updateParallax, { passive: true });
    updateParallax();
}

/* ── Scroll-Triggered Animations ─────────────────────────────────────── */
function initAnimations() {
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate-in');
                observer.unobserve(entry.target);
            }
        });
    }, observerOptions);

    // Observe glass cards and feature cards for reveal animation
    document.querySelectorAll('.glass-card, .feature-card, .route-card, .stat-item').forEach(el => {
        el.style.opacity = '0';
        el.style.transform = 'translateY(30px)';
        el.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
        observer.observe(el);
    });

    // Add staggered delay
    document.querySelectorAll('.features-grid .glass-card').forEach((card, i) => {
        card.style.transitionDelay = `${i * 0.1}s`;
    });

    document.querySelectorAll('.routes-grid .glass-card').forEach((card, i) => {
        card.style.transitionDelay = `${i * 0.08}s`;
    });

    document.querySelectorAll('.stats-grid .stat-item').forEach((item, i) => {
        item.style.transitionDelay = `${i * 0.15}s`;
    });
}

// Style for animated-in elements
const animStyle = document.createElement('style');
animStyle.textContent = `
    .animate-in {
        opacity: 1 !important;
        transform: translateY(0) !important;
    }
`;
document.head.appendChild(animStyle);

/* ── Auto-Remove Flash Messages ──────────────────────────────────────── */
function autoRemoveFlash() {
    const container = document.getElementById('flashContainer');
    if (container) {
        setTimeout(() => {
            container.style.transition = 'opacity 0.5s ease';
            container.style.opacity = '0';
            setTimeout(() => container.remove(), 500);
        }, 5000);
    }
}

/* ── Smooth Scroll for Anchor Links ──────────────────────────────────── */
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            e.preventDefault();
            target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
    });
});

/* ── Utility: Format Currency ────────────────────────────────────────── */
function formatCurrency(amount) {
    return '₹' + Number(amount).toLocaleString('en-IN');
}

/* ── Utility: Show Toast Notification ────────────────────────────────── */
function showToast(message, type = 'info') {
    let container = document.getElementById('flashContainer');
    if (!container) {
        container = document.createElement('div');
        container.className = 'flash-container';
        container.id = 'flashContainer';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `flash-msg ${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(40px)';
        setTimeout(() => toast.remove(), 500);
    }, 4000);
}

/* ── Counter Animation for Stats ─────────────────────────────────────── */
function animateCounters() {
    const counters = document.querySelectorAll('.stat-item h3');
    counters.forEach(counter => {
        const text = counter.textContent;
        const match = text.match(/[\d,]+/);
        if (!match) return;

        const target = parseInt(match[0].replace(/,/g, ''));
        const suffix = text.replace(match[0], '');
        let current = 0;
        const increment = Math.ceil(target / 60);

        const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
                current = target;
                clearInterval(timer);
            }
            counter.textContent = current.toLocaleString() + suffix;
        }, 30);
    });
}

// Trigger counter animation when stats section is visible
const statsSection = document.querySelector('.stats-section');
if (statsSection) {
    const statsObserver = new IntersectionObserver((entries) => {
        if (entries[0].isIntersecting) {
            animateCounters();
            statsObserver.unobserve(statsSection);
        }
    }, { threshold: 0.3 });
    statsObserver.observe(statsSection);
}

/* ── Keyboard shortcut: Press '/' to focus search ────────────────────── */
document.addEventListener('keydown', (e) => {
    if (e.key === '/' && document.activeElement.tagName !== 'INPUT') {
        e.preventDefault();
        const searchInput = document.getElementById('fromCity');
        if (searchInput) searchInput.focus();
    }
});

/* ── Loading shimmer for empty states ────────────────────────────────── */
function createShimmer(container, count = 3) {
    for (let i = 0; i < count; i++) {
        const shimmer = document.createElement('div');
        shimmer.className = 'glass-card';
        shimmer.style.cssText = `
            height: 120px;
            margin-bottom: 1rem;
            background: linear-gradient(90deg, var(--clr-surface) 25%, var(--clr-surface-2) 50%, var(--clr-surface) 75%);
            background-size: 200% 100%;
            animation: shimmer 1.5s infinite;
        `;
        container.appendChild(shimmer);
    }
}

// Shimmer animation
const shimmerStyle = document.createElement('style');
shimmerStyle.textContent = `
    @keyframes shimmer {
        from { background-position: 200% 0; }
        to   { background-position: -200% 0; }
    }
`;
document.head.appendChild(shimmerStyle);
