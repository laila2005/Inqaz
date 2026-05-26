describe('Inqaz Command Center Operator Dashboard — End-to-End Test Suite', () => {
    const baseUrl = 'http://localhost:8000';

    beforeEach(() => {
        // Clear local storage and tokens before each test
        cy.clearLocalStorage();
        cy.visit(`${baseUrl}/dashboard`);
    });

    it('1. Should display the secure login overlay if unauthenticated', () => {
        cy.get('#login-overlay').should('be.visible');
        cy.get('.login-card h2').should('contain', 'Inqaz Command System');
        cy.get('button[type="submit"]').should('contain', 'Authenticate Access');
    });

    it('2. Should show error message on invalid login credentials', () => {
        cy.get('#login-user').type('admin');
        cy.get('#login-pass').type('wrongpassword');
        cy.get('#login-form').submit();

        cy.get('#login-error')
            .should('be.visible')
            .and('contain', 'Invalid secure username or credentials');
    });

    it('3. Should login successfully and render the active incidents dashboard', () => {
        // Type correct credentials
        cy.get('#login-user').type('admin');
        cy.get('#login-pass').type('Inqaz2026!');
        cy.get('#login-form').submit();

        // Overlay should fade/hide
        cy.get('#login-overlay').should('not.be.visible');

        // Brand and WebSocket Live indicator should exist
        cy.get('.brand-text h2').should('contain', 'INQAZ');
        cy.get('#ws-indicator').should('exist');
    });

    it('4. Should support tab switching between Incidents, Map, and Analytics panels', () => {
        // Authenticate first
        cy.get('#login-user').type('admin');
        cy.get('#login-pass').type('Inqaz2026!');
        cy.get('#login-form').submit();

        // Switch to Map tab
        cy.get('.menu-item[data-tab="tab-map"]').click();
        cy.get('.menu-item[data-tab="tab-map"]').should('have.class', 'active');
        cy.get('#tab-map').should('have.class', 'active');
        cy.get('#incident-map').should('be.visible');

        // Switch to Analytics tab
        cy.get('.menu-item[data-tab="tab-analytics"]').click();
        cy.get('.menu-item[data-tab="tab-analytics"]').should('have.class', 'active');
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
