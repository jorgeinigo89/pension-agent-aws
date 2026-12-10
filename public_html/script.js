document.addEventListener('DOMContentLoaded', function() {
    // Mobile menu toggle functionality
    const mobileMenuToggle = document.querySelector('.mobile-menu-toggle');
    const navLinks = document.querySelector('.nav-links');

    if (mobileMenuToggle) {
        mobileMenuToggle.addEventListener('click', function() {
            this.classList.toggle('active');
            navLinks.classList.toggle('active');
        });

        // Close menu when clicking on a link
        const navLinkItems = document.querySelectorAll('.nav-links a');
        navLinkItems.forEach(link => {
            link.addEventListener('click', () => {
                mobileMenuToggle.classList.remove('active');
                navLinks.classList.remove('active');
            });
        });

        // Close menu when clicking outside
        document.addEventListener('click', function(event) {
            const isClickInsideMenu = navLinks.contains(event.target);
            const isClickOnToggle = mobileMenuToggle.contains(event.target);
            
            if (!isClickInsideMenu && !isClickOnToggle && navLinks.classList.contains('active')) {
                mobileMenuToggle.classList.remove('active');
                navLinks.classList.remove('active');
            }
        });
    }

    // Tab switching functionality
    const tabButtons = document.querySelectorAll('.tab-btn');
    const calculatorForms = document.querySelectorAll('.calculator-form');

    tabButtons.forEach(button => {
        button.addEventListener('click', () => {
            // Remove active class from all buttons and forms
            tabButtons.forEach(btn => btn.classList.remove('active'));
            calculatorForms.forEach(form => form.classList.remove('active'));

            // Add active class to clicked button and corresponding form
            button.classList.add('active');
            const formId = `${button.dataset.tab}-form`;
            document.getElementById(formId).classList.add('active');
        });
    });

    // Python API endpoint (Flask server at api/server.py)
    const API_URL = 'http://localhost:5050/calculate';

    // Form submission handling
    const forms = document.querySelectorAll('.calculator-form');
    const resultsSection = document.querySelector('.calculator-results');
    const resultsContent = document.querySelector('.results-content');
    const backButton = document.querySelector('.back-btn');

    forms.forEach(form => {
        form.addEventListener('submit', async function(e) {
            e.preventDefault();

            // Get form data
            const formData = new FormData(form);
            const data = Object.fromEntries(formData.entries());

            // Validate NSS format
            if (!/^\d{11}$/.test(data.nss)) {
                alert('Please enter a valid 11-digit NSS number');
                return;
            }

            // Derive law from form id ("ley73-form" → "ley73")
            const law = form.id.replace('-form', '');
            const payload = {
                law,
                name: data.name,
                email: data.email,
                nss: data.nss,
                balance: parseFloat(data.balance),
                wage: parseFloat(data.wage),
            };

            // Show loading state
            const submitBtn = form.querySelector('.calculate-btn');
            const originalLabel = submitBtn.textContent;
            submitBtn.textContent = 'Calculating…';
            submitBtn.disabled = true;

            try {
                const response = await fetch(API_URL, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload),
                });

                const result = await response.json();

                if (!response.ok) {
                    alert(`Calculation error: ${result.error || 'Unknown error'}`);
                    return;
                }

                displayResults(result);
                resultsSection.style.display = 'block';
                form.closest('.calculator-forms').style.display = 'none';
            } catch (err) {
                alert(
                    'Could not reach the calculation server.\n' +
                    'Make sure it is running: python api/server.py'
                );
                console.error('[calculator] fetch error:', err);
            } finally {
                submitBtn.textContent = originalLabel;
                submitBtn.disabled = false;
            }
        });
    });

    // Back button functionality
    if (backButton) {
        backButton.addEventListener('click', () => {
            resultsSection.style.display = 'none';
            document.querySelector('.calculator-forms').style.display = 'block';
        });
    }

    // Membership plan selection
    const membershipCards = document.querySelectorAll('.membership-card');
    const membershipButtons = document.querySelectorAll('.membership-card .membership-btn');
    const defaultButtonLabel = 'Get Started';
    const selectedButtonLabel = 'Selected';

    if (membershipCards.length) {
        membershipButtons.forEach(button => {
            button.addEventListener('click', () => {
                membershipCards.forEach(card => card.classList.remove('selected'));
                membershipButtons.forEach(btn => {
                    btn.textContent = defaultButtonLabel;
                    btn.setAttribute('aria-pressed', 'false');
                });

                const selectedCard = button.closest('.membership-card');
                selectedCard.classList.add('selected');
                button.textContent = selectedButtonLabel;
                button.setAttribute('aria-pressed', 'true');
            });
        });
    }

    // Display results returned from the Python API
    function displayResults(r) {
        const fmt = (n) => parseFloat(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

        const extraRow = r.replacement_rate !== undefined
            ? `<div class="result-box">
                   <span class="result-label">Replacement Rate</span>
                   <span class="result-value">${r.replacement_rate}%</span>
               </div>`
            : '';

        resultsContent.innerHTML = `
            <div class="result-item">
                <h4>${r.law}</h4>
                <div class="result-grid">
                    <div class="result-box">
                        <span class="result-label">Current Balance</span>
                        <span class="result-value">$${fmt(r.current_balance)}</span>
                    </div>
                    <div class="result-box">
                        <span class="result-label">Projected AFORE Balance</span>
                        <span class="result-value">$${fmt(r.projected_afore_balance)}</span>
                    </div>
                    <div class="result-box">
                        <span class="result-label">Monthly Contribution</span>
                        <span class="result-value">$${fmt(r.monthly_contribution)}</span>
                    </div>
                    <div class="result-box">
                        <span class="result-label">Estimated Monthly Pension</span>
                        <span class="result-value">$${fmt(r.estimated_monthly_pension)}</span>
                    </div>
                    <div class="result-box">
                        <span class="result-label">Years to Retirement</span>
                        <span class="result-value">${r.years_to_retirement}</span>
                    </div>
                    ${extraRow}
                </div>
            </div>
        `;
    }
}); 