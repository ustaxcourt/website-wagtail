import { checkA11y } from "../../support/commands";

describe("DAWSON How to e-file a Petition guide", () => {
    beforeEach(() => {
        cy.viewport(1440, 1000);
        cy.visit("/dawson-how-to-e-file-a-petition/");
    });

    it("renders the breadcrumb, introduction, reminder, and numbered phases", () => {
        cy.get('[data-testid="page-title"]').should("contain.text", "How to e-file a petition");
        cy.get(".petitioner-breadcrumb-link")
            .should("contain.text", "DAWSON User Guides & Electronic Filing Instructions")
            .and("have.attr", "href")
            .and("match", /dawson-user-guides/);
        cy.get(".blue-page-links-bar").should("not.exist");
        cy.get(".detailed-timeline-header-text").should(
            "contain.text",
            "Before starting the e-filing process",
        );
        cy.get(".enhanced-page").should(
            "not.contain.text",
            "After the title, the page’s introductory text is displayed.",
        );
        cy.get(".detailed-timeline-warning")
            .find("h2.detailed-timeline-warning-heading")
            .should("contain.text", "Important Reminder")
            .and("have.css", "text-transform", "uppercase");
        cy.get(".detailed-timeline-warning")
            .and("contain.text", "Petitions received after this time may be untimely, and your case may be dismissed.");
        cy.get(".detailed-timeline-warning-sr-label")
            .should("have.text", "Warning");
        cy.get(".detailed-timeline-accordion-content p")
            .first()
            .should("have.css", "font-size", "16px");
        cy.get(".detailed-timeline-warning-content p")
            .should("have.css", "font-size", "16px");
        cy.get(".petitioner-breadcrumb").should(
            "have.css",
            "font-size",
            "16px",
        );

        const phaseTitles = [
            "Before You Electronically File a Petition",
            "Create a DAWSON Account",
            "Start Your Case and File Your Petition",
            "Electronically File Documents and Other Actions in DAWSON",
        ];
        cy.get(".detailed-timeline-phase").should("have.length", phaseTitles.length);
        cy.get(".detailed-timeline-phase h2.detailed-timeline-accordion-title")
            .should("have.length", phaseTitles.length);
        phaseTitles.forEach((title, index) => {
            cy.get(".detailed-timeline-phase")
                .eq(index)
                .should("have.class", "bubble-number")
                .and("contain.text", title)
                .then(($phase) => {
                    const bubble = getComputedStyle($phase[0], "::before");
                    expect(bubble.content).to.equal("counter(bubbleitem)");
                    expect(bubble.counterIncrement).to.equal("bubbleitem 1");
                });
        });
    });

    it("opens first phase and collapse other three phases by default and supports collapse and expand", () => {
        cy.get(".detailed-timeline-expand-button")
            .should("have.attr", "aria-expanded", "false")
            .and("contain.text", "Expand All");
        cy.get(".detailed-timeline-accordion-content.hidden").should("have.length", 3);

        cy.get(".detailed-timeline-expand-button").click()
            .should("have.attr", "aria-expanded", "true")
            .and("contain.text", "Collapse All");
        cy.get(".detailed-timeline-accordion-content").should("be.visible");

        cy.get(".detailed-timeline-expand-button").click()
            .should("have.attr", "aria-expanded", "false")
            .and("contain.text", "Expand All");
        cy.get(".detailed-timeline-accordion-content.hidden").should("have.length", 4);

        cy.get(".detailed-timeline-expand-button").click()
            .should("have.attr", "aria-expanded", "true")
            .and("contain.text", "Collapse All");
        cy.get(".detailed-timeline-accordion-content").should("be.visible");
    });

    it("prints the page title and expanded guide content", () => {
        cy.get(".detailed-timeline-expand-button").click().click()
            .should("have.attr", "aria-expanded", "false");
        cy.get(".detailed-timeline-accordion-content.hidden").should("have.length", 4);
        cy.window().then((window) => cy.stub(window, "print").as("nativePrint"));
        cy.get(".detailed-timeline-print-button").should("contain.text", "Print").click();

        cy.get(".detailed-timeline-print-host")
            .should("contain.text", "How to e-file a petition");
        cy.get(".detailed-timeline-print-host .detailed-timeline-header-text p")
            .should("exist");
        cy.get(".detailed-timeline-print-host .detailed-timeline-warning")
            .should("exist");
        cy.get(".detailed-timeline-print-host .enhanced-page")
            .should("not.exist");
        cy.get(".detailed-timeline-print-host .detailed-timeline-rectangle")
            .should("have.length", 1)
            .find(".detailed-timeline-title-block h1")
            .should("have.text", "How to e-file a petition");
        cy.get(".detailed-timeline-print-host")
            .should("contain.text", "Before starting the e-filing process")
            .and("contain.text", "A petition should only be filed once.");
        cy.get(".detailed-timeline-print-host .detailed-timeline-phase")
            .should("have.length", 4);
        cy.get(".detailed-timeline-print-host .detailed-timeline-accordion-content.hidden")
            .should("not.exist");
        cy.get(".detailed-timeline-print-host .detailed-timeline-accordion-header-button")
            .each(($button) => expect($button).to.have.attr("aria-expanded", "true"));
        cy.get(".detailed-timeline-accordion-content.hidden").should("have.length", 4);
        cy.get("@nativePrint").should("have.been.calledOnce");
    });

    [375, 600, 768, 834, 1024, 1200].forEach((width) => {
        it(`uses petitioner-page responsive styling at ${width}px`, () => {
            cy.viewport(width, 1000);
            cy.visit("/petitioners-timeline/");

            const styleProperties = {
                ".enhanced-page": ["padding-top", "padding-right", "padding-bottom", "padding-left"],
                '[data-testid="page-title"]': ["font-size", "line-height", "font-weight"],
                ".detailed-timeline-header": ["align-items", "gap"],
                ".detailed-timeline-controls": ["padding-bottom"],
                ".detailed-timeline-expand-button": ["font-size", "padding", "min-height"],
                ".detailed-timeline-expand-button-icon": ["width", "height"],
                ".detailed-timeline-accordion-title": ["font-size", "padding"],
            };

            cy.document().then((referenceDocument) => {
                const referenceStyles = Object.entries(styleProperties).map(([selector, properties]) => {
                    const element = referenceDocument.querySelector(selector);
                    expect(element, selector).not.to.be.null;
                    const styles = referenceDocument.defaultView!.getComputedStyle(element!);
                    return { selector, properties: properties.map((property) => [property, styles.getPropertyValue(property)]) };
                });

                cy.visit("/dawson-how-to-e-file-a-petition/");
                cy.document().then((guideDocument) => {
                    referenceStyles.forEach(({ selector, properties }) => {
                        const element = guideDocument.querySelector(selector);
                        expect(element, selector).not.to.be.null;
                        const styles = guideDocument.defaultView!.getComputedStyle(element!);
                        properties.forEach(([property, value]) => {
                            expect(styles.getPropertyValue(property), `${selector} ${property}`).to.equal(value);
                        });
                    });
                });
            });

            if (width < 480) {
                cy.get(".detailed-timeline-controls").then(($controls) => {
                    const controls = $controls[0].getBoundingClientRect();
                    cy.get(".detailed-timeline-control-button").each(($button) => {
                        const button = $button[0].getBoundingClientRect();
                        expect(button.width).to.be.at.least(controls.width - 8);
                        expect(button.right).to.be.at.most(controls.right);
                    });
                });
            }

            cy.get(".detailed-timeline-expand-button").should("contain.text", "Expand All");
            cy.get(".detailed-timeline-accordion-content").should("be.visible");
            cy.get(".enhanced-page").should(($page) => {
                expect($page[0].scrollWidth).to.be.at.most($page[0].clientWidth);
            });
        });
    });

    it("preserves the desktop design", () => {
        cy.get(".enhanced-page")
            .should("have.css", "padding-left", "32px")
            .and("have.css", "padding-top", "48px");
        cy.get('[data-testid="page-title"]').should("have.css", "font-size", "32px");
        cy.get(".detailed-timeline-expand-button")
            .should("have.css", "width", "130px")
            .and("have.css", "font-size", "16px");

        cy.get('[data-testid="page-title"]').then(($title) => {
            const titleBottom = $title[0].getBoundingClientRect().bottom;
            cy.get(".detailed-timeline-header-text > p").should(($intro) => {
                const introTop = $intro[0].getBoundingClientRect().top;
                expect(introTop - titleBottom).to.be.at.most(32);
            });
        });
    });

    [1201, 1440].forEach((width) => {
        it(`has no space beneath the control buttons at ${width}px`, () => {
            cy.viewport(width, 1000);
            cy.get(".detailed-timeline-controls").then(($controls) => {
                const controlsBottom = $controls[0].getBoundingClientRect().bottom;
                cy.get(".detailed-timeline-control-button").each(($button) => {
                    expect($button[0].getBoundingClientRect().bottom)
                        .to.be.closeTo(controlsBottom, 1);
                });
            });
        });
    });

    [1536, 768].forEach((width) => {
        it(`matches practitioner heading typography at ${width}px`, () => {
            cy.viewport(width, 1000);
            cy.visit("/practitioners/");

            cy.get('[data-testid="page-title"]').then(($title) => {
                const titleSize = getComputedStyle($title[0]).fontSize;
                cy.visit("/dawson-how-to-e-file-a-petition/");
                cy.get('[data-testid="page-title"]').should("have.css", "font-size", titleSize);
                cy.get(".detailed-timeline-accordion-header-button")
                    .should("have.css", "font-size", width > 768 ? "20px" : "18px");
            });
        });
    });

    it("passes the accessibility audit", () => {
        checkA11y(".enhanced-page");
    });
});
