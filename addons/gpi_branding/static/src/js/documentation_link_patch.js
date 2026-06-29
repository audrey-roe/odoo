/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { DocumentationLink } from "@web/views/widgets/documentation_link/documentation_link";

// White-label: repoint in-app "documentation" links away from odoo.com.
// Absolute paths (full URLs) are left untouched; relative doc paths are
// rebased onto the GPI docs site.
const GPI_DOCS_BASE = "https://www.gpi.com/docs";

patch(DocumentationLink.prototype, {
    get url() {
        const path = this.props.path || "";
        if (/^https?:\/\//.test(path)) {
            return path;
        }
        return GPI_DOCS_BASE + path;
    },
});
