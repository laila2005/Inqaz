const { test, expect } = require('@playwright/test');

test.describe('Inqaz Command Center Operator Dashboard — Playwright Test Suite', () => {
    const baseUrl = 'http://localhost:8000';

    test.beforeEach(async ({ page }) => {
        // Clear local storage and tokens before each test
        await page.goto(`${baseUrl}/dashboard`);
        await page.evaluate(() => localStorage.clear());
        await page.reload();
    });

    test('1. Should display secure login overlay when unauthenticated', async ({ page }) => {
        const overlay = page.locator('#login-overlay');
        await expect(overlay).toBeVisible();
        await expect(page.locator('.login-card h2')).toContainText('Inqaz Command System');
    });

    test('2. Should render error alert when entering incorrect password', async ({ page }) => {
        await page.fill('#login-user', 'admin');
        await page.fill('#login-pass', 'wrong_pass');
        await page.click('button[type="submit"]');

        const errorLabel = page.locator('#login-error');
        await expect(errorLabel).toBeVisible();
        await expect(errorLabel).toContainText('Invalid secure username or credentials');
    });

    test('3. Should complete login successfully with correct credentials and store authorization token', async ({ page }) => {
        await page.fill('#login-user', 'admin');
        await page.fill('#login-pass', 'Inqaz2026!');
        await page.click('button[type="submit"]');

        // Login overlay should be hidden after correct authentication
        await expect(page.locator('#login-overlay')).toBeHidden();

        // WebSocket indicator should be visible
        const wsIndicator = page.locator('#ws-indicator');
        await expect(wsIndicator).toBeVisible();

        // Ensure token was saved in localStorage
        const token = await page.evaluate(() => localStorage.getItem('inqaz_token'));
        expect(token).not.toBeNull();
    });

    test('4. Should support tab clicks and navigate between panels', async ({ page }) => {
        // Authenticate
        await page.fill('#login-user', 'admin');
        await page.fill('#login-pass', 'Inqaz2026!');
        await page.click('button[type="submit"]');

        // Click Map tab
        await page.click('.menu-item[data-tab="tab-map"]');
        const activeTab = page.locator('.menu-item.active');
        await expect(activeTab).toBeVisible();
        await expect(page.locator('#tab-map')).toHaveClass(/active/);

        // Click Analytics tab
        await page.click('.menu-item[data-tab="tab-analytics"]');
        await expect(page.locator('#tab-analytics')).toHaveClass(/active/);
        await expect(page.locator('#chart-type')).toBeAttached();
    });

    test('5. Should open modal on incident row click and display quick resolution note controls', async ({ page }) => {
        // Authenticate
        await page.fill('#login-user', 'admin');
        await page.fill('#login-pass', 'Inqaz2026!');
        await page.click('button[type="submit"]');

        // Wait for incidents list to render
        await page.waitForSelector('#incidents-tbody');
        
        // Locate first clickable incident row
        const firstRow = page.locator('#incidents-tbody tr.clickable').first();
        if (await firstRow.count() > 0) {
            await firstRow.click();

            // Verify detail modal opened
            const modalOverlay = page.locator('#modal-overlay');
            await expect(modalOverlay).toHaveClass(/open/);

            // Verify resolution actions exist
            await expect(page.locator('.detail-actions')).toBeVisible();
            await expect(page.locator('#notes-input')).toBeVisible();

            // Click Close button
            await page.click('.modal-close');
            await expect(modalOverlay).not.toHaveClass(/open/);
        }
    });
});
