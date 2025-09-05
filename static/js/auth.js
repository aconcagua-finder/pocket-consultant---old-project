// Auth Page Interactive Features
document.addEventListener('DOMContentLoaded', function() {
    // Initialize form interactions
    initializeForm();
    
    // Password visibility toggle
    initPasswordToggle();
    
    // Form validation
    initFormValidation();
    
    // Auto-focus first input
    autoFocusFirstInput();
});

// Removed particle animation function

// Initialize form interactions
function initializeForm() {
    const form = document.querySelector('.auth-form');
    const submitBtn = document.querySelector('.btn-auth');
    
    if (form && submitBtn) {
        form.addEventListener('submit', function(e) {
            // Add loading state
            submitBtn.classList.add('loading');
            submitBtn.querySelector('.btn-text').textContent = 'Загрузка...';
        });
    }
    
    // Add input focus effects
    const inputs = document.querySelectorAll('.form-control, .textinput, .emailinput, .passwordinput');
    inputs.forEach(input => {
        // Add wrapper for better styling
        if (!input.parentElement.classList.contains('form-input-wrapper')) {
            const wrapper = document.createElement('div');
            wrapper.className = 'form-input-wrapper';
            input.parentNode.insertBefore(wrapper, input);
            wrapper.appendChild(input);
        }
        
        // Focus effects
        input.addEventListener('focus', function() {
            this.parentElement.classList.add('focused');
        });
        
        input.addEventListener('blur', function() {
            this.parentElement.classList.remove('focused');
            // Validate on blur
            validateInput(this);
        });
        
        // Real-time validation for email
        if (input.type === 'email' || input.classList.contains('emailinput')) {
            input.addEventListener('input', function() {
                validateEmail(this);
            });
        }
    });
}

// Password visibility toggle
function initPasswordToggle() {
    const passwordInputs = document.querySelectorAll('input[type="password"], .passwordinput');
    
    passwordInputs.forEach(input => {
        // Check if toggle already exists
        if (input.parentElement.querySelector('.password-toggle')) return;
        
        const wrapper = document.createElement('div');
        wrapper.className = 'password-input-wrapper';
        input.parentNode.insertBefore(wrapper, input);
        wrapper.appendChild(input);
        
        const toggleBtn = document.createElement('button');
        toggleBtn.type = 'button';
        toggleBtn.className = 'password-toggle';
        toggleBtn.innerHTML = `
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path class="eye-open" d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                <circle class="eye-open" cx="12" cy="12" r="3"/>
                <path class="eye-closed" d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24" style="display:none"/>
                <line class="eye-closed" x1="1" y1="1" x2="23" y2="23" style="display:none"/>
            </svg>
        `;
        
        wrapper.appendChild(toggleBtn);
        
        toggleBtn.addEventListener('click', function() {
            const type = input.type === 'password' ? 'text' : 'password';
            input.type = type;
            
            // Toggle icon
            const eyeOpen = toggleBtn.querySelectorAll('.eye-open');
            const eyeClosed = toggleBtn.querySelectorAll('.eye-closed');
            
            if (type === 'text') {
                eyeOpen.forEach(el => el.style.display = 'none');
                eyeClosed.forEach(el => el.style.display = 'block');
            } else {
                eyeOpen.forEach(el => el.style.display = 'block');
                eyeClosed.forEach(el => el.style.display = 'none');
            }
        });
    });
}

// Form validation
function initFormValidation() {
    const form = document.querySelector('.auth-form');
    if (!form) return;
    
    // Check if it's registration form
    const isRegisterForm = form.id === 'registerForm';
    
    if (isRegisterForm) {
        // Removed password strength indicator - only show errors
        
        // Password match validation
        const passwordInput = form.querySelector('input[name="password1"], #id_password1');
        const password2Input = form.querySelector('input[name="password2"], #id_password2');
        if (passwordInput && password2Input) {
            password2Input.addEventListener('input', function() {
                if (this.value !== passwordInput.value) {
                    this.classList.add('is-invalid');
                    this.classList.remove('is-valid');
                    showError(this, 'Пароли не совпадают');
                } else if (this.value) {
                    this.classList.add('is-valid');
                    this.classList.remove('is-invalid');
                    clearError(this);
                }
            });
        }
    }
}

// Validate individual input
function validateInput(input) {
    if (!input.value) {
        input.classList.remove('is-valid', 'is-invalid');
        return;
    }
    
    if (input.checkValidity()) {
        input.classList.add('is-valid');
        input.classList.remove('is-invalid');
    } else {
        input.classList.add('is-invalid');
        input.classList.remove('is-valid');
    }
}

// Email validation
function validateEmail(input) {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    
    if (!input.value) {
        input.classList.remove('is-valid', 'is-invalid');
        return;
    }
    
    if (emailRegex.test(input.value)) {
        input.classList.add('is-valid');
        input.classList.remove('is-invalid');
    } else {
        input.classList.add('is-invalid');
        input.classList.remove('is-valid');
    }
}

// Removed password strength checker

// Show error message
function showError(input, message) {
    clearError(input);
    
    const errorDiv = document.createElement('div');
    errorDiv.className = 'invalid-feedback';
    errorDiv.textContent = message;
    
    const wrapper = input.closest('.form-group, .mb-3, div');
    if (wrapper) {
        wrapper.appendChild(errorDiv);
    }
}

// Clear error message
function clearError(input) {
    const wrapper = input.closest('.form-group, .mb-3, div');
    if (wrapper) {
        const existingError = wrapper.querySelector('.invalid-feedback');
        if (existingError) {
            existingError.remove();
        }
    }
}

// Auto-focus first input
function autoFocusFirstInput() {
    const firstInput = document.querySelector('.auth-form input:not([type="hidden"])');
    if (firstInput) {
        setTimeout(() => {
            firstInput.focus();
        }, 500); // Delay for animation
    }
}

// Keyboard navigation improvements
document.addEventListener('keydown', function(e) {
    // Enter key submits form from any input
    if (e.key === 'Enter') {
        const activeElement = document.activeElement;
        if (activeElement && activeElement.tagName === 'INPUT') {
            const form = activeElement.closest('form');
            if (form && !activeElement.classList.contains('is-invalid')) {
                // Don't submit if there are validation errors
                const invalidInputs = form.querySelectorAll('.is-invalid');
                if (invalidInputs.length === 0) {
                    form.querySelector('.btn-auth')?.click();
                }
            }
        }
    }
});

// Smooth scroll for anchor links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function(e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth',
                block: 'center'
            });
        }
    });
});