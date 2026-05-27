const { test, expect } = require('@playwright/test');

test.describe('Inqaz Command Center React Operator Dashboard — Playwright Test Suite', () => {
    const baseUrl = 'http://localhost:8000';

    test.beforeEach(async ({ page }) => {
        // Clear local storage and tokens before each test to force login cards
        await page.goto(`${baseUrl}/dashboard`);
        await page.evaluate(() => localStorage.clear());
        await page.reload();
    });

    test('1. Should display secure login overlay when unauthenticated', async ({ page }) => {
        const overlay = page.locator('#login-overlay');
        await expect(overlay).toBeVisible();
        await expect(page.locator('h1')).toContainText('National Emergency Portal');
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

        // Ensure token was saved in localStorage under inqaz_token
        const token = await page.evaluate(() => localStorage.getItem('inqaz_token'));
        expect(token).not.toBeNull();
    });

    test('4. Should display Cairo LTR layouts and support lang switch toggles', async ({ page }) => {
        // Authenticate
        await page.fill('#login-user', 'admin');
        await page.fill('#login-pass', 'Inqaz2026!');
        await page.click('button[type="submit"]');

        // By default language should be English
        await expect(page.locator('aside h2')).toContainText('Inqaz Dispatcher');

        // Click Arabic language switch button in the sidebar
        await page.click('aside button:has-text("تفعيل اللغة العربية")');

        // Language should transition to Arabic
        await expect(page.locator('aside h2')).toContainText('مراقب إنقاذ');
    });

    test('5. Should render React Cairo Operations Grid with key widgets', async ({ page }) => {
        // Authenticate
        await page.fill('#login-user', 'admin');
        await page.fill('#login-pass', 'Inqaz2026!');
        await page.click('button[type="submit"]');

        // Verify Sidebar, Analytics Grid, and Incidents container panel are mounted simultaneously
        await expect(page.locator('aside')).toBeVisible();
        await expect(page.locator('.grid.grid-cols-1').first()).toBeVisible(); // Analytics grid
        
        // Assert on the incidents widget container (which renders empty state or live table)
        await expect(page.locator('.glass-panel').last()).toBeVisible();
    });
});

