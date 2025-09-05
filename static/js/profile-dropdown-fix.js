// Profile Dropdown Fix
(function() {
    'use strict';
    
    // Wait for DOM to be fully loaded
    function initProfileDropdown() {
        const profileButton = document.getElementById('profileButton');
        const profileDropdown = document.getElementById('profileDropdown');
        
        if (!profileButton || !profileDropdown) {
            console.log('Profile elements not found, retrying...');
            // Retry after a short delay if elements aren't found
            setTimeout(initProfileDropdown, 500);
            return;
        }
        
        console.log('Initializing profile dropdown');
        
        let isOpen = false;
        
        // Remove any existing event listeners
        const newButton = profileButton.cloneNode(true);
        profileButton.parentNode.replaceChild(newButton, profileButton);
        
        // Get the fresh reference
        const button = document.getElementById('profileButton');
        const dropdown = document.getElementById('profileDropdown');
        
        // Toggle dropdown on button click
        button.addEventListener('click', function(e) {
            e.stopPropagation();
            e.preventDefault();
            
            if (isOpen) {
                closeDropdown();
            } else {
                openDropdown();
            }
        });
        
        // Close dropdown when clicking outside
        document.addEventListener('click', function(e) {
            if (!dropdown.contains(e.target) && !button.contains(e.target) && isOpen) {
                closeDropdown();
            }
        });
        
        // Close dropdown on Escape key
        document.addEventListener('keydown', function(e) {
            if (e.key === 'Escape' && isOpen) {
                closeDropdown();
                button.focus();
            }
        });
        
        // Prevent dropdown clicks from closing it
        dropdown.addEventListener('click', function(e) {
            e.stopPropagation();
        });
        
        function openDropdown() {
            isOpen = true;
            dropdown.classList.add('show');
            button.setAttribute('aria-expanded', 'true');
            dropdown.setAttribute('aria-hidden', 'false');
            console.log('Dropdown opened');
        }
        
        function closeDropdown() {
            isOpen = false;
            dropdown.classList.remove('show');
            button.setAttribute('aria-expanded', 'false');
            dropdown.setAttribute('aria-hidden', 'true');
            console.log('Dropdown closed');
        }
        
        // Keyboard navigation within dropdown
        dropdown.addEventListener('keydown', function(e) {
            const items = Array.from(dropdown.querySelectorAll('.dropdown-item'));
            const currentIndex = items.indexOf(document.activeElement);
            
            switch(e.key) {
                case 'ArrowDown':
                    e.preventDefault();
                    const nextIndex = (currentIndex + 1) % items.length;
                    items[nextIndex].focus();
                    break;
                    
                case 'ArrowUp':
                    e.preventDefault();
                    const prevIndex = currentIndex <= 0 ? items.length - 1 : currentIndex - 1;
                    items[prevIndex].focus();
                    break;
                    
                case 'Home':
                    e.preventDefault();
                    items[0].focus();
                    break;
                    
                case 'End':
                    e.preventDefault();
                    items[items.length - 1].focus();
                    break;
            }
        });
        
        console.log('Profile dropdown initialized successfully');
    }
    
    // Initialize on DOMContentLoaded
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initProfileDropdown);
    } else {
        // DOM is already loaded
        initProfileDropdown();
    }
    
    // Also reinitialize if the sidebar is toggled (in case it affects the dropdown)
    if (window.toggleSidebar) {
        const originalToggle = window.toggleSidebar;
        window.toggleSidebar = function() {
            originalToggle();
            // Reinitialize dropdown after sidebar toggle animation
            setTimeout(initProfileDropdown, 300);
        };
    }
})();