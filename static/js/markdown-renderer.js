// Markdown Renderer for chat messages
class MarkdownRenderer {
    constructor() {
        // Initialize markdown-it with proper options
        this.md = window.markdownit({
            html: true,
            linkify: true,
            typographer: true,
            breaks: true,
            highlight: function (str, lang) {
                if (lang && Prism.languages[lang]) {
                    try {
                        return Prism.highlight(str, Prism.languages[lang], lang);
                    } catch (e) {
                        console.error('Prism highlight error:', e);
                    }
                }
                return '';
            }
        });

        // Add task list support if plugin is available
        if (window.markdownitTaskLists) {
            this.md.use(window.markdownitTaskLists);
        }

        // Configure renderer rules for better list formatting
        this.setupRendererRules();
    }

    setupRendererRules() {
        // Configure links to open in new tab for external URLs
        const defaultLinkRender = this.md.renderer.rules.link_open || function(tokens, idx, options, env, renderer) {
            return renderer.renderToken(tokens, idx, options);
        };

        this.md.renderer.rules.link_open = function(tokens, idx, options, env, renderer) {
            const token = tokens[idx];
            const href = token.attrGet('href');
            
            // Check if it's an external link (contains cfunalog.ru or xn--c1ayacncdp.xn--p1ai)
            if (href && (href.includes('cfunalog.ru') || href.includes('xn--c1ayacncdp.xn--p1ai') || href.includes('utm_source=pocket_consultant'))) {
                token.attrSet('target', '_blank');
                token.attrSet('rel', 'noopener noreferrer');
            }
            
            return defaultLinkRender(tokens, idx, options, env, renderer);
        };

        // Ensure proper list rendering
        const defaultRender = this.md.renderer.rules.list_item_open || function(tokens, idx, options, env, renderer) {
            return renderer.renderToken(tokens, idx, options);
        };

        this.md.renderer.rules.list_item_open = function(tokens, idx, options, env, renderer) {
            const token = tokens[idx];
            if (token.markup === '•' || token.markup === '-') {
                token.attrSet('class', 'bullet-item');
            }
            return defaultRender(tokens, idx, options, env, renderer);
        };

        // Add custom styling for bullet points
        this.md.renderer.rules.bullet_list_open = function() {
            return '<ul style="list-style-type: disc; padding-left: 20px; margin: 10px 0;">';
        };

        this.md.renderer.rules.ordered_list_open = function() {
            return '<ol style="padding-left: 20px; margin: 10px 0;">';
        };
    }

    render(text, options = {}) {
        try {
            // Remove special tags
            text = text.replace(/^\[REFUSAL\]\s*/i, '');
            text = text.replace(/^\[ANSWER\]\s*/i, '');
            text = text.replace(/^\[ASK\]\s*/i, '');

            // Render markdown
            let html = this.md.render(text);

            // Process citations
            html = html.replace(/\[(\d+)\]/g, (match, num) => {
                return `<a href="#custom-source-${num}" class="citation-link" onclick="scrollToCustomSource(${num}); return false;"><sup>[${num}]</sup></a>`;
            });

            // Add copy buttons to tables
            html = this.addTableCopyButtons(html);

            // Sanitize HTML with DOMPurify if available
            if (window.DOMPurify) {
                html = DOMPurify.sanitize(html, {
                    ADD_TAGS: ['sup'],
                    ADD_ATTR: ['onclick', 'href', 'class', 'style', 'data-table-id', 'target', 'rel'],
                    ALLOW_DATA_ATTR: true
                });
            }

            return html;
        } catch (err) {
            console.error('MarkdownRenderer error:', err);
            // Return fallback formatting
            return this.fallbackFormat(text);
        }
    }

    addTableCopyButtons(html) {
        // Add unique IDs and copy buttons to tables
        let tableCounter = 0;
        html = html.replace(/<table[^>]*>[\s\S]*?<\/table>/gi, (match) => {
            const tableId = `table-${Date.now()}-${tableCounter++}`;
            return `
                <div class="table-container">
                    <div data-table-id="${tableId}">${match}</div>
                    <button class="table-copy-button" onclick="copyTableToClipboard('${tableId}')">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                            <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
                        </svg>
                        <span>Копировать таблицу</span>
                    </button>
                </div>
            `;
        });
        return html;
    }

    fallbackFormat(text) {
        // Basic fallback formatting if markdown-it fails
        text = text
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.+?)\*/g, '<em>$1</em>')
            .replace(/^# (.+)$/gm, '<h1>$1</h1>')
            .replace(/^## (.+)$/gm, '<h2>$1</h2>')
            .replace(/^### (.+)$/gm, '<h3>$1</h3>')
            .replace(/^- (.+)$/gm, '<li>$1</li>')
            .replace(/^\d+\. (.+)$/gm, '<li>$1</li>');

        // Wrap list items
        text = text.replace(/(<li>.*<\/li>\n?)+/g, function(match) {
            return '<ul style="list-style-type: disc; padding-left: 20px;">' + match + '</ul>';
        });

        // Process citations
        text = text.replace(/\[(\d+)\]/g, (match, num) => {
            return `<a href="#custom-source-${num}" class="citation-link" onclick="scrollToCustomSource(${num}); return false;"><sup>[${num}]</sup></a>`;
        });

        return text;
    }
}

// Initialize and expose globally
window.markdownRenderer = new MarkdownRenderer();
console.log('✅ MarkdownRenderer initialized');