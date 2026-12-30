import { checkA11y } from "../../support/commands";

describe("DAWSON FAQs", () => {
    const filters = () => cy.get("[data-faq-filter]");
    const visibleQuestions = () => cy.get("[data-faq-item]:visible");

    beforeEach(() => {
        cy.viewport(1280, 800);
        cy.visit("/dawson-faqs/");
        cy.get("[data-faq]").should("exist");
    });

    it("passes axe checks", () => {
        checkA11y("[data-faq]");
    });

    it("lists every question under one page with filter tags", () => {
        cy.get("h1").should("contain.text", "Frequently Asked Questions About DAWSON");
        filters().should("have.length", 9);
        visibleQuestions().should("have.length", 23);
    });

    it("filters by topic", () => {
        filters().contains("Filing & Fees").click();
        filters().contains("Filing & Fees").should("have.attr", "aria-pressed", "true");
        visibleQuestions().each(($item) => {
            cy.wrap($item).should("have.attr", "data-filtertag", "filing-fees");
        });
        filters().contains("All").click();
        visibleQuestions().should("have.length", 23);
    });

    it("shows the side cards first, then the five resource cards, with no rail title", () => {
        cy.get(".petitioner-resource-rail .petitioner-resource-rail-heading").should("not.exist");
        cy.get(".petitioner-resource-rail .quick-access-tile-link").should("have.length", 5);
        cy.get(".petitioner-resource-items > [role='listitem']").then(($items) => {
            expect($items.eq(0).text()).to.contain("Clerk");
            expect($items.eq(1).text()).to.contain("Legal Help");
            expect($items.eq(2).find(".quick-access-tile-link").length).to.equal(1);
        });
    });

    it("sends an old DAWSON FAQ address to the new page", () => {
        cy.request({ url: "/dawson-faqs-basics/", followRedirect: false }).then((response) => {
            expect(response.status).to.be.oneOf([301, 302]);
            expect(response.redirectedToUrl).to.match(/\/dawson-faqs\/?$/);
        });
    });

    for (const [name, width, height] of [
        ["tablet", 768, 1024],
        ["mobile", 375, 812],
    ] as const) {
        it(`has no horizontal scroll on ${name}`, () => {
            cy.viewport(width, height);
            cy.visit("/dawson-faqs/");
            cy.get("[data-faq]").should("exist");
            cy.document().then((doc) => {
                expect(doc.documentElement.scrollWidth).to.be.at.most(width);
            });
        });
    }
});
