/**
 * ============================================================================
 * TouchDesigner Web UI Plugin - Backgrounds Module
 * ============================================================================
 * Handles dynamic generation of 6 background types.
 */

window.TDBackgrounds = {
    element: null,
    canvasCtx: null,
    particleInterval: null,
    _resizeListener: null,
    
    settings: {
        type: 'solid',
        config: {}
    },

    init: function(globalConfig, pageOverrideConfig) {
        // Merge configs, page override takes precedence
        if (globalConfig) this.settings = { ...this.settings, ...globalConfig };
        if (pageOverrideConfig) {
            this.settings.type = pageOverrideConfig.type || this.settings.type;
            this.settings.config = { ...this.settings.config, ...(pageOverrideConfig.config || {}) };
        }

        // Create or get background container
        if (!this.element) {
            this.element = document.createElement('div');
            this.element.id = 'td-background';
            document.body.prepend(this.element);
            
            // Base styles
            Object.assign(this.element.style, {
                position: 'fixed',
                top: '0',
                left: '0',
                width: '100vw',
                height: '100vh',
                zIndex: '-1', // Ensure it's behind everything
                pointerEvents: 'none',
                overflow: 'hidden'
            });
        }

        this.applyBackground();
    },

    applyBackground: function() {
        // Clear previous state
        this.element.innerHTML = '';
        this.element.style.background = 'none';
        if (this.particleInterval) {
            cancelAnimationFrame(this.particleInterval);
            this.particleInterval = null;
        }
        if (this._resizeListener) {
            window.removeEventListener('resize', this._resizeListener);
            this._resizeListener = null;
        }
        
        const type = this.settings.type;
        const conf = this.settings.config;

        switch(type) {
            case 'solid':
                this.element.style.backgroundColor = conf.color || 'var(--td-bg-base)';
                break;
                
            case 'gradient': {
                const angle = conf.angle || 135;
                const colors = (conf.colors || ['var(--td-bg-base)', 'var(--td-accent-secondary)']).join(', ');
                this.element.style.background = `linear-gradient(${angle}deg, ${colors})`;
                break;
            }
                
            case 'animated-gradient': {
                const aColors = (conf.colors || ['#050505', '#0a1628', '#050505']).join(', ');
                const aAngle = conf.angle || 135;
                this.element.style.background = `linear-gradient(${aAngle}deg, ${aColors})`;
                this.element.style.backgroundSize = '400% 400%';
                
                // Inject keyframes if not exists
                if (!document.getElementById('td-anim-bg-style')) {
                    const style = document.createElement('style');
                    style.id = 'td-anim-bg-style';
                    style.innerHTML = `@keyframes gradientShift { 0% {background-position: 0% 50%;} 50% {background-position: 100% 50%;} 100% {background-position: 0% 50%;} }`;
                    document.head.appendChild(style);
                }
                
                this.element.style.animation = `gradientShift ${conf.speed || '15s'} ease infinite`;
                break;
            }
                
            case 'image': {
                this.element.style.backgroundImage = `url('${conf.src || ''}')`;
                this.element.style.backgroundSize = conf.size || 'cover';
                this.element.style.backgroundPosition = conf.position || 'center';
                this.element.style.opacity = conf.opacity !== undefined ? conf.opacity : 1;
                break;
            }
                
            case 'video':
                const video = document.createElement('video');
                video.src = conf.src || '';
                video.autoplay = true;
                video.loop = true;
                video.muted = true;
                video.playsInline = true;
                
                Object.assign(video.style, {
                    width: '100%',
                    height: '100%',
                    objectFit: 'cover',
                    opacity: conf.opacity !== undefined ? conf.opacity : 1
                });
                
                video.playbackRate = conf.playbackRate || 1;
                this.element.appendChild(video);
                break;
                
            case 'particles':
                this.initParticles(conf);
                break;
                
            default:
                this.element.style.backgroundColor = 'var(--td-bg-base)';
        }
    },
    
    initParticles: function(conf) {
        // Lightweight particle system
        this.element.style.backgroundColor = conf.bgColor || 'var(--td-bg-base)';
        
        const canvas = document.createElement('canvas');
        Object.assign(canvas.style, {
            width: '100%',
            height: '100%',
            position: 'absolute',
            top: '0',
            left: '0'
        });
        
        this.element.appendChild(canvas);
        const ctx = canvas.getContext('2d');
        
        let width, height;
        const particles = [];
        
        const count = conf.count || 50;
        const color = conf.color || 'rgba(0, 161, 155, 0.5)';
        const maxSpeed = conf.speed || 1;
        const maxSize = conf.size || 3;
        const connected = conf.connected !== false;
        
        function resize() {
            width = canvas.width = window.innerWidth;
            height = canvas.height = window.innerHeight;
        }
        
        this._resizeListener = resize;
        window.addEventListener('resize', resize);
        resize();
        
        for (let i = 0; i < count; i++) {
            particles.push({
                x: Math.random() * width,
                y: Math.random() * height,
                vx: (Math.random() - 0.5) * maxSpeed * 2,
                vy: (Math.random() - 0.5) * maxSpeed * 2,
                radius: Math.random() * maxSize + 1
            });
        }
        
        const draw = () => {
            ctx.clearRect(0, 0, width, height);
            
            for (let i = 0; i < particles.length; i++) {
                const p = particles[i];
                
                p.x += p.vx;
                p.y += p.vy;
                
                if (p.x < 0 || p.x > width) p.vx *= -1;
                if (p.y < 0 || p.y > height) p.vy *= -1;
                
                ctx.beginPath();
                ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
                ctx.fillStyle = color;
                ctx.fill();
                
                if (connected) {
                    for (let j = i + 1; j < particles.length; j++) {
                        const p2 = particles[j];
                        const dx = p.x - p2.x;
                        const dy = p.y - p2.y;
                        const distSq = dx*dx + dy*dy;
                        
                        // Squared-distance check avoids expensive sqrt for distant pairs
                        if (distSq < 22500) { // 150 * 150
                            const dist = Math.sqrt(distSq);
                            ctx.beginPath();
                            ctx.strokeStyle = color.replace(/[\d\.]+\)$/g, `${1 - dist/150})`);
                            ctx.lineWidth = 1;
                            ctx.moveTo(p.x, p.y);
                            ctx.lineTo(p2.x, p2.y);
                            ctx.stroke();
                        }
                    }
                }
            }
            
            this.particleInterval = requestAnimationFrame(draw);
        };
        
        draw();
    }
};
