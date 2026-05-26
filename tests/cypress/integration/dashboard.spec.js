describe('Inqaz Command Center Operator Dashboard — End-to-End Test Suite', () => {
    const baseUrl = 'http://localhost:8000';

    beforeEach(() => {
        // Clear local storage and tokens before each test
        cy.clearLocalStorage();
        cy.visit(`${baseUrl}/dashboard`);
    });

    it('1. Should display the secure login overlay if unauthenticated', () => {
        cy.get('#login-overlay').should('be.visible');
        cy.get('h2').should('contain', 'Inqaz System Access');
        cy.get('button[type="submit"]').should('contain', 'Secure Login');
    });

    it('2. Should show error message on invalid login credentials', () => {
        cy.get('#login-user').type('admin');
        cy.get('#login-pass').type('wrongpassword');
        cy.get('#login-form').submit();

        cy.get('#login-error')
            .should('be.visible')
            .and('contain', 'Invalid username or password');
    });

    it('3. Should login successfully and render the active incidents dashboard', () => {
        // Type correct credentials (configured in backend Form Auth: admin / Inqaz2026!)
        cy.get('#login-user').type('admin');
        cy.get('#login-pass').type('Inqaz2026!');
        cy.get('#login-form').submit();

        // Overlay should fade/hide
        cy.get('#login-overlay').should('not.be.visible');

        // Brand and WebSocket Live indicator should exist
        cy.get('h1').should('contain', 'Inqaz');
        cy.get('#ws-indicator').should('exist');
    });

    it('4. Should support tab switching between Incidents, Map, and Analytics panels', () => {
        // Authenticate first
        cy.get('#login-user').type('admin');
        cy.get('#login-pass').type('Inqaz2026!');
        cy.get('#login-form').submit();

        // Switch to Map tab
        cy.get('.tab-btn').contains('Map').click();
        cy.get('.tab-btn').contains('Map').should('have.class', 'active');
        cy.get('#tab-map').should('have.class', 'active');
        cy.get('#incident-map').should('be.visible');

        // Switch to Analytics tab
        cy.get('.tab-btn').contains('Analytics').click();
        cy.get('.tab-btn').contains('Analytics').should('have.class', 'active');
        cy.get('#tab-analytics').should('have.class', 'active');
        cy.get('#chart-type').should('exist');
    });

    it('5. Should load dynamic incident modal details and handle status modifications', () => {
        // Authenticate
        cy.get('#login-user').type('admin');
        cy.get('#login-pass').type('Inqaz2026!');
        cy.get('#login-form').submit();

        // Ensure table has at least one incident row
        cy.get('#incidents-tbody').should('exist');
        cy.get('#incidents-tbody tr').first().click();

        // Modal should open
        cy.get('#modal-overlay').should('have.class', 'open');
        cy.get('#modal-title').should('contain', 'Incident #');

        // Verify action buttons exist in modal
        cy.get('.btn-respond').should('exist');
        cy.get('.btn-resolve').should('exist');
        cy.get('.btn-dismiss').should('exist');

        // Close modal
        cy.get('.modal-close').click();
        cy.get('#modal-overlay').should('not.have.class', 'open');
    });
});
