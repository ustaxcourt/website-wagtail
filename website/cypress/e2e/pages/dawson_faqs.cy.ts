import { checkA11y } from "../../support/commands";

describe("DAWSON FAQs", () => {
    const filters = () => cy.get("[data-faq-filter]");
    const visibleQuestions = () => cy.get("[data-faq-item]:visible");
    const expandAll = () => cy.get("[data-faq-expand-all]");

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
        visibleQuestions().should("have.length", 22);
    });

    it("filters by topic", () => {
        filters().contains("Filing & Fees").click();
        filters().contains("Filing & Fees").should("have.attr", "aria-pressed", "true");
        visibleQuestions().each(($item) => {
            cy.wrap($item).should("have.attr", "data-filtertag", "filing-fees");
        });
        filters().contains("All").click();
        visibleQuestions().should("have.length", 22);
    });

    it("expands and collapses all visible questions", () => {
        expandAll().should("be.visible").and("have.text", "Expand All");
        expandAll().click();
        cy.get("[data-faq-answer]:visible").should("have.length", 22);
        expandAll().should("have.text", "Collapse All");
        expandAll().click();
        cy.get("[data-faq-answer]:visible").should("have.length", 0);
        expandAll().should("have.text", "Expand All");
    });

    it("expands only the questions in the active filter", () => {
        filters().contains("Filing & Fees").click();
        expandAll().click();
        cy.get("[data-faq-answer]:visible").should("have.length", 2);
        expandAll().should("have.text", "Collapse All");
    });

    it("opens the right question from an old fragment link", () => {
        cy.visit("/dawson-faqs-case-management/#FAQS7");
        cy.location("pathname").should("eq", "/dawson-faqs/");
        cy.get("#digital-signatures [data-faq-answer]").should("be.visible");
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
            expandAll().should("be.visible");
            expandAll().click();
            cy.get("[data-faq-answer]:visible").should("have.length", 22);
            cy.document().then((doc) => {
                expect(doc.documentElement.scrollWidth).to.be.at.most(width);
            });
        });
    }
});
