/**
 * Admin Page Edit Validation
 *
 * This test logs into the Wagtail admin, navigates to the pages listing,
 * expands the Home page children, and tests each page for editability.
 */

import type { AdminPage } from '../support/commands';

describe('Admin Page Edit Validation', () => {
  const ROOT_PAGE_ID = 1;
  const ADMIN_USERNAME = Cypress.env('ADMIN_USERNAME') || 'admin';
  const ADMIN_PASSWORD = Cypress.env('ADMIN_PASSWORD') || 'ustcAdminPW!';

  let allPages: AdminPage[] = [];
  let testResults: Array<{
    pageId: string;
    title: string;
    status: 'success' | 'failed';
    error?: string;
  }> = [];

  it('logs in and collects all page IDs from admin interface', () => {
    // Login to admin first
    cy.adminLogin(ADMIN_USERNAME, ADMIN_PASSWORD);

    // Walk the page tree from the root, collecting every page
    const collectPagesUnder = (parentIds: number[], found: AdminPage[] = []): Cypress.Chainable<AdminPage[]> => {
      if (parentIds.length === 0) {
        return cy.wrap(found, { log: false });
      }
      const [parentId, ...rest] = parentIds;
      return cy.getAdminChildPages(parentId).then((children) => {
        const nextParents = children.filter((page) => page.meta.has_children).map((page) => page.id);
        return collectPagesUnder([...rest, ...nextParents], [...found, ...children]);
      });
    };

    collectPagesUnder([ROOT_PAGE_ID]).then((pages) => {
      allPages = pages;
      cy.task('log', `Found ${allPages.length} pages to check`);

      cy.then(() => {
        expect(allPages.length).to.be.greaterThan(0, 'Should find pages to test');
      });

      // Test each page sequentially using cy.wrap and .each()
      cy.wrap(allPages).each((page: AdminPage) => {
      const pageId = page.id.toString();

      const title = page.title;

      // Visit the edit page and capture the response
      cy.request({
        url: `/admin/pages/${pageId}/edit/`,
        failOnStatusCode: false
      }).then((response) => {
        let status: 'success' | 'failed' = 'success';
        let error: string | undefined;

        // Check HTTP status code first
        if (response.status >= 400) {
          status = 'failed';
          error = `HTTP ${response.status} error`;
        } else {
          // Visit the page for DOM checks only if HTTP request was successful
          cy.visit(`/admin/pages/${pageId}/edit/`, {
            timeout: 15000,
            failOnStatusCode: false
          });

          // Wait for page to stabilize
          cy.wait(500);

          // Check response status and content
          cy.url().then((currentUrl) => {
            if (!currentUrl.includes('/edit/')) {
              status = 'failed';
              error = 'Page redirected or failed to load edit interface';
            } else {
              // Check page content for errors
              cy.get('body').then(($body) => {
                // Check if redirected to login (indicates auth failure)
                if ($body.find('input[name="username"], input[name="password"]').length > 0) {
                  status = 'failed';
                  error = 'Redirected to login - authentication issue';
                } else {
                  // Check for actual error pages by looking at more specific indicators
                  const hasErrorPage = $body.find('h1').text().includes('Server Error') ||
                                       $body.find('h1').text().includes('Not Found') ||
                                       $body.find('.error-page, .server-error').length > 0;

                  const hasWagtailEditForm = $body.find('form[action*="/edit/"], .page-editor, .tab-nav, input[name="title"], input[name="slug"]').length > 0;
                  const hasSubmitButton = $body.find('button[type="submit"], input[type="submit"]').length > 0;

                  if (hasErrorPage) {
                    status = 'failed';
                    error = 'Error page detected';
                  } else if (!hasWagtailEditForm) {
                    status = 'failed';
                    error = 'No Wagtail edit form found on page';
                  } else if (!hasSubmitButton) {
                    status = 'failed';
                    error = 'Edit form missing submit button';
                  }
                  // If we reach here with no errors, status remains 'success'
                }

                // Print result to STDOUT immediately with color formatting
                const statusText = status === 'success' ? 'Editable' : `Not Editable (${error}).`;
                const coloredOutput = status === 'success'
                  ? `Page ID: ${pageId}, Title: ${title}. ${statusText}.`
                  : `\x1b[31mPage ID: ${pageId}, Title: ${title}. ${statusText}\x1b[0m`;
                cy.task('log', coloredOutput);

                // Record result
                testResults.push({
                  pageId,
                  title,
                  status,
                  error
                });
              });
            }
          });
        }

        // If HTTP request failed, record the result immediately
        if (response.status >= 400) {
          const statusText = `Not Editable (${error})`;
          const coloredOutput = `\x1b[31mPage ID: ${pageId}, Title: ${title}. ${statusText}\x1b[0m`;
          cy.task('log', coloredOutput);

          testResults.push({
            pageId,
            title,
            status,
            error
          });
        }
      });
      }).then(() => {
        // After all pages are tested, check if any failed and fail the test
        const failedPages = testResults.filter(r => r.status === 'failed');
        if (failedPages.length > 0) {
          const failedList = failedPages.map(p => `${p.pageId} (${p.title}): ${p.error}`).join(', ');
          throw new Error(`${failedPages.length} pages are not editable: ${failedList}`);
        }
      });
    });
  });

  after(() => {
    // Generate comprehensive report
    const total = testResults.length;
    const successful = testResults.filter(r => r.status === 'success').length;
    const failed = testResults.filter(r => r.status === 'failed').length;
    const successRate = total > 0 ? Math.round((successful / total) * 100) : 0;

    // Group failures by error type
    const errorGroups: Record<string, typeof testResults> = {};
    testResults.filter(r => r.status === 'failed').forEach(result => {
      const errorType = result.error?.split(' - ')[0] || 'Unknown error';
      if (!errorGroups[errorType]) {
        errorGroups[errorType] = [];
      }
      errorGroups[errorType].push(result);
    });

    // Console output
    console.log('\n' + '='.repeat(80));
    console.log('ADMIN PAGE EDIT VALIDATION RESULTS');
    console.log('='.repeat(80));
    console.log(`Total pages tested: ${total}`);
    console.log(`Successfully editable: ${successful}`);
    console.log(`Failed to edit: ${failed}`);
    console.log(`Success rate: ${successRate}%`);
    console.log('='.repeat(80));

    if (failed > 0) {
      console.log('\nFAILED PAGES:');
      console.log('-'.repeat(40));

      Object.entries(errorGroups).forEach(([errorType, results]) => {
        console.log(`\n${errorType} (${results.length} pages):`);
        results.slice(0, 10).forEach(result => {
          console.log(`  - ${result.title} (ID: ${result.pageId})`);
        });
        if (results.length > 10) {
          console.log(`  ... and ${results.length - 10} more`);
        }
      });
    }

    // Log final results
    console.log(`\n✅ Admin edit validation completed! ${successRate}% success rate.`);

    // Only fail if no pages were found at all
    if (total === 0) {
      console.log('\n❌ No pages were found to test.');
      throw new Error('No pages found to test');
    }
  });
});
