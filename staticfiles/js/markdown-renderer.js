/**
 * Advanced Markdown Renderer for Legal AI Chat
 * Supports tables, code highlighting, animations, and security features
 * Version 1.3 - Fixed initialization and list processing
 */

console.log('🚀 Loading markdown-renderer.js v1.3');

// Define helper functions FIRST, before class definition
window.copyCodeToClipboard = function(button) {
    const codeBlock = button.parentElement.nextElementSibling;
    const code = codeBlock.textContent;
    
    navigator.clipboard.writeText(code).then(() => {
        const originalHTML = button.innerHTML;
        button.innerHTML = '<i class="fas fa-check"></i> Скопировано!';
        button.classList.add('copied');
        
        setTimeout(() => {
            button.innerHTML = originalHTML;
            button.classList.remove('copied');
        }, 2000);
    }).catch(err => {
        console.error('Failed to copy code:', err);
    });
};

window.toggleCitations = function(button, total) {
    const container = button.closest('.citations-container');
    const hiddenItems = container.querySelectorAll('.citation-hidden');
    
    if (button.classList.contains('expanded')) {
        // Collapse
        hiddenItems.forEach(item => item.style.display = 'none');
        button.innerHTML = `<i class="fas fa-chevron-down"></i> Показать все источники (${total})`;
        button.classList.remove('expanded');
    } else {
        // Expand
        hiddenItems.forEach(item => item.style.display = 'flex');
        button.innerHTML = `<i class="fas fa-chevron-up"></i> Скрыть дополнительные источники`;
        button.classList.add('expanded');
    }
};

class MarkdownRenderer {
    constructor() {
        console.log('📝 Initializing MarkdownRenderer class');
        this.md = null;
        this.initializeMarkdownIt();
        
        // Cache for rendered content
        this.renderCache = new Map();
        this.maxCacheSize = 100;
        
        // Animation settings - DISABLED
        this.enableAnimations = false;  // Animations disabled completely to fix citation issues
        this.typewriterSpeed = 0; // Not used anymore
    }

    initializeMarkdownIt() {
        // Check if markdown-it is loaded
        if (!window.markdownit) {
            console.error('❌ markdown-it library not loaded!');
            return;
        }
        
        console.log('✅ markdown-it library found, initializing...');
        
        try {
            // Configure markdown-it with all features
            this.md = window.markdownit({
                html: true,  // Allow HTML to render citation links
                xhtmlOut: false,
                breaks: true,
                langPrefix: 'language-',
                linkify: true,
                typographer: true,
                quotes: '""\'\'',
                highlight: (str, lang) => {
                    // Use Prism.js for syntax highlighting
                    if (lang && window.Prism && window.Prism.languages[lang]) {
                        try {
                            const highlighted = window.Prism.highlight(
                                str,
                                window.Prism.languages[lang],
                                lang
                            );
                            return `<pre class="language-${lang}"><code class="language-${lang}">${highlighted}</code></pre>`;
                        } catch (err) {
                            console.error('Prism highlighting error:', err);
                        }
                    }
                    // Fallback - escape HTML manually
                    const escaped = str.replace(/[&<>"']/g, (m) => {
                        const escapeMap = {
                            '&': '&amp;',
                            '<': '&lt;',
                            '>': '&gt;',
                            '"': '&quot;',
                            "'": '&#39;'
                        };
                        return escapeMap[m];
                    });
                    return `<pre class="language-${lang}"><code class="language-${lang}">${escaped}</code></pre>`;
                }
            });

            console.log('✅ markdown-it initialized successfully');

            // Enable plugins if available
            this.loadPlugins();
            
            // Setup custom rules
            this.setupCustomRules();
            
        } catch (err) {
            console.error('❌ Failed to initialize markdown-it:', err);
            this.md = null;
        }
    }

    loadPlugins() {
        try {
            // Try different possible names for the task lists plugin
            const taskListPlugin = window.markdownitTaskLists || 
                                  window.markdownItTaskLists || 
                                  window['markdown-it-task-lists'];
            
            if (taskListPlugin) {
                this.md.use(taskListPlugin, { enabled: true });
                console.log('✅ Task lists plugin loaded');
            } else {
                console.log('ℹ️ Task lists plugin not found, skipping');
            }
        } catch (err) {
            console.warn('Failed to load plugins:', err);
        }
    }

    setupCustomRules() {
        if (!this.md || !this.md.renderer) {
            console.error('Markdown-it not properly initialized for custom rules');
            return;
        }
        
        try {
            // Custom renderer for tables
            this.md.renderer.rules.table_open = function() {
                return '<div class="table-wrapper"><table class="markdown-table">';
            };
            
            this.md.renderer.rules.table_close = function() {
                return '</table></div>';
            };

            // Custom renderer for blockquotes
            this.md.renderer.rules.blockquote_open = function() {
                return '<blockquote class="markdown-blockquote">';
            };

            // Custom renderer for code blocks
            const defaultFenceRenderer = this.md.renderer.rules.fence;
            this.md.renderer.rules.fence = (tokens, idx, options, env, renderer) => {
                const token = tokens[idx];
                const info = token.info ? this.md.utils.unescapeAll(token.info).trim() : '';
                const lang = info ? info.split(/\s+/g)[0] : '';
                
                if (lang && window.Prism && window.Prism.languages[lang]) {
                    try {
                        const highlighted = window.Prism.highlight(
                            token.content,
                            window.Prism.languages[lang],
                            lang
                        );
                        return `<div class="code-block-wrapper">
                            <div class="code-block-header">
                                <span class="code-block-lang">${lang}</span>
                                <button class="copy-code-btn" onclick="copyCodeToClipboard(this)">
                                    <i class="fas fa-copy"></i> Копировать
                                </button>
                            </div>
                            <pre class="language-${lang}"><code class="language-${lang}">${highlighted}</code></pre>
                        </div>`;
                    } catch (err) {
                        console.error('Code block highlighting error:', err);
                    }
                }
                
                // Fallback to default renderer
                if (defaultFenceRenderer) {
                    return defaultFenceRenderer(tokens, idx, options, env, renderer);
                }
                return `<pre><code>${token.content}</code></pre>`;
            };
            
            console.log('✅ Custom rules setup completed');
        } catch (err) {
            console.error('Error setting up custom markdown rules:', err);
        }
    }

    /**
     * Preprocess text to fix common issues
     */
    preprocessText(text) {
        // Convert long dashes at the start of lines to proper list markers
        text = text.replace(/^— /gm, '- ');
        text = text.replace(/^– /gm, '- ');
        
        // Ensure lists have proper spacing
        text = text.replace(/^- ([^\n]+)$/gm, '\n- $1');
        
        // Fix multiple consecutive list items
        text = text.replace(/\n\n+(?=-\s)/g, '\n');
        
        return text;
    }

    /**
     * Main render function with caching and animations
     */
    render(text, options = {}) {
        console.log('🎨 Rendering markdown, length:', text?.length || 0);
        
        if (!this.md) {
            console.error('❌ Markdown-it not initialized, using fallback!');
            return this.fallbackRender(text);
        }
        
        // Clean service labels
        text = this.cleanServiceLabels(text);
        
        // Preprocess text for better list handling
        text = this.preprocessText(text);
        
        // Check cache
        const cacheKey = this.getCacheKey(text, options);
        if (this.renderCache.has(cacheKey)) {
            return this.renderCache.get(cacheKey);
        }
        
        try {
            // Render markdown WITHOUT touching citations
            let rendered = this.md.render(text);
            
            // Sanitize FIRST, before adding citations
            if (window.DOMPurify) {
                rendered = window.DOMPurify.sanitize(rendered, {
                    ADD_ATTR: ['target', 'rel', 'class', 'onclick', 'href', 'id'],
                    ADD_TAGS: ['button', 'i', 'sup', 'a'],
                    ALLOWED_TAGS: [
                        'p', 'br', 'strong', 'em', 'u', 's', 'code', 'pre',
                        'blockquote', 'ul', 'ol', 'li', 'table', 'thead', 'tbody',
                        'tr', 'th', 'td', 'a', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
                        'div', 'span', 'button', 'i', 'input', 'sup'
                    ],
                    ALLOWED_ATTR: ['href', 'class', 'onclick', 'target', 'rel', 'id']
                });
            }
            
            // Process citations DIRECTLY without placeholders
            // Replace [1], [2], etc. with citation links
            rendered = rendered.replace(/\[(\d+)\]/g, (match, num) => {
                const citationHtml = `<a href="#custom-source-${num}" class="citation-link" onclick="scrollToCustomSource(${num}); return false;"><sup>[${num}]</sup></a>`;
                console.log(`🔗 Replaced citation [${num}]`);
                return citationHtml;
            });
            
            // Wrap in container
            rendered = `<div class="markdown-content${options.animate ? ' animated' : ''}">${rendered}</div>`;
            
            // Update cache
            this.updateCache(cacheKey, rendered);
            
            return rendered;
            
        } catch (err) {
            console.error('❌ Render error:', err);
            return this.fallbackRender(text);
        }
    }

    /**
     * Fallback render when markdown-it fails
     */
    fallbackRender(text) {
        console.log('⚠️ Using fallback renderer');
        
        // Clean service labels
        text = this.cleanServiceLabels(text);
        
        // Basic markdown processing
        text = text
            // Headers
            .replace(/^### (.+)$/gm, '<h3>$1</h3>')
            .replace(/^## (.+)$/gm, '<h2>$1</h2>')
            .replace(/^# (.+)$/gm, '<h1>$1</h1>')
            // Bold and italic
            .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.+?)\*/g, '<em>$1</em>')
            // Convert long dashes to list items
            .replace(/^[—–]\s+(.+)$/gm, '<li>$1</li>')
            .replace(/^-\s+(.+)$/gm, '<li>$1</li>')
            .replace(/^\d+\.\s+(.+)$/gm, '<li>$1</li>')
            // Line breaks
            .replace(/\n{3,}/g, '\n\n');
        
        // Wrap consecutive list items in <ul>
        text = text.replace(/(<li>.*<\/li>\n?)+/g, (match) => {
            return `<ul>${match}</ul>`;
        });
        
        // Wrap in paragraphs
        const parts = text.split('\n\n').map(p => {
            p = p.trim();
            if (!p) return '';
            if (p.match(/^<[hul]/)) return p; // Headers, lists
            return `<p>${p}</p>`;
        });
        
        let result = parts.join('\n');
        
        // Process citations DIRECTLY without placeholders
        result = result.replace(/\[(\d+)\]/g, (match, num) => {
            const citationHtml = `<a href="#custom-source-${num}" class="citation-link" onclick="scrollToCustomSource(${num}); return false;"><sup>[${num}]</sup></a>`;
            console.log(`🔗 [Fallback] Replaced citation [${num}]`);
            return citationHtml;
        });
        
        return `<div class="markdown-content">${result}</div>`;
    }


    /**
     * Render with typewriter animation effect - OPTIMIZED VERSION
     */
    async renderWithTypewriter(text, container, options = {}) {
        console.log('🎬 Starting typewriter animation with text length:', text.length);
        
        // Clean service labels first
        text = this.cleanServiceLabels(text);
        
        // Preprocess text for better list handling
        text = this.preprocessText(text);
        
        // Typewriter is disabled, but keeping compatibility
        const processedText = text;
        const citationMap = new Map();
        
        // Get the fully rendered version for reference
        const fullyRendered = this.render(text, { ...options, animate: false });
        
        // Clear container and setup
        container.innerHTML = '<div class="markdown-content typewriter-active"></div>';
        const contentDiv = container.querySelector('.markdown-content');
        
        // Split into words while preserving citation placeholders
        const words = processedText.split(/\s+/);
        
        // Type out content word by word
        let currentText = '';
        let wordIndex = 0;
        let lastRenderTime = 0;
        const minRenderInterval = 10; // Minimum time between renders for smoothness
        
        return new Promise((resolve) => {
            const animateWord = () => {
                if (wordIndex >= words.length) {
                    // Set the final fully rendered content
                    container.innerHTML = fullyRendered;
                    console.log('✅ Typewriter animation complete with citations preserved');
                    resolve();
                    return;
                }
                
                // Add next word
                currentText += (wordIndex > 0 ? ' ' : '') + words[wordIndex];
                
                // Render markdown with citations
                const now = Date.now();
                if (now - lastRenderTime >= minRenderInterval) {
                    try {
                        let rendered;
                        if (this.md) {
                            // First render markdown
                            rendered = this.md.render(currentText);
                            // Citations are processed directly in render now
                        } else {
                            // Fallback rendering
                            rendered = this.fallbackRender(currentText);
                        }
                        contentDiv.innerHTML = rendered;
                        lastRenderTime = now;
                    } catch (err) {
                        console.error('❌ Render error during animation:', err);
                    }
                }
                
                wordIndex++;
                
                // Auto-scroll if needed
                if (options.scrollContainer) {
                    options.scrollContainer.scrollTop = options.scrollContainer.scrollHeight;
                }
                
                // Use requestAnimationFrame for smoother animation
                setTimeout(() => requestAnimationFrame(animateWord), this.typewriterSpeed);
            };
            
            // Start animation
            requestAnimationFrame(animateWord);
        });
    }

    /**
     * Clean service labels from text
     */
    cleanServiceLabels(text) {
        const labelsToRemove = ['[REFUSAL]', '[ANSWER]', '[ASK]'];
        labelsToRemove.forEach(label => {
            if (text.startsWith(label)) {
                text = text.substring(label.length).trim();
            }
        });
        return text;
    }


    /**
     * Cache management
     */
    getCacheKey(text, options) {
        return `${text.substring(0, 100)}_${JSON.stringify(options)}`;
    }

    updateCache(key, value) {
        if (this.renderCache.size >= this.maxCacheSize) {
            const firstKey = this.renderCache.keys().next().value;
            this.renderCache.delete(firstKey);
        }
        this.renderCache.set(key, value);
    }

    clearCache() {
        this.renderCache.clear();
    }

    /**
     * Format citations/sources section
     */
    formatCitations(citations) {
        if (!citations || !Array.isArray(citations) || citations.length === 0) {
            return '';
        }

        const maxVisible = 3;
        const hasMore = citations.length > maxVisible;

        let html = `
            <div class="citations-container">
                <div class="citations-header">
                    <i class="fas fa-book"></i>
                    <span>Источники информации:</span>
                </div>
                <div class="citations-list">
        `;

        citations.forEach((citation, index) => {
            const isHidden = index >= maxVisible;
            html += `
                <div class="citation-item ${isHidden ? 'citation-hidden' : ''}" id="custom-source-${index + 1}">
                    <span class="citation-number">${index + 1}.</span>
                    <a href="${citation}" target="_blank" rel="noopener noreferrer" class="citation-link-external">
                        ${this.formatCitationUrl(citation)}
                        <i class="fas fa-external-link-alt"></i>
                    </a>
                </div>
            `;
        });

        html += `</div>`;

        if (hasMore) {
            html += `
                <button class="show-more-citations" onclick="toggleCitations(this, ${citations.length})">
                    <i class="fas fa-chevron-down"></i>
                    Показать все источники (${citations.length})
                </button>
            `;
        }

        html += `</div>`;
        return html;
    }

    /**
     * Format citation URL for display
     */
    formatCitationUrl(url) {
        try {
            const urlObj = new URL(url);
            return urlObj.hostname + (urlObj.pathname !== '/' ? urlObj.pathname : '');
        } catch {
            return url;
        }
    }
}

// Initialize renderer when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        try {
            window.markdownRenderer = new MarkdownRenderer();
            console.log('✅ MarkdownRenderer initialized successfully on DOM ready!');
        } catch (error) {
            console.error('❌ Failed to initialize MarkdownRenderer:', error);
        }
    });
} else {
    // DOM already loaded
    try {
        window.markdownRenderer = new MarkdownRenderer();
        console.log('✅ MarkdownRenderer initialized successfully!');
    } catch (error) {
        console.error('❌ Failed to initialize MarkdownRenderer:', error);
    }
}