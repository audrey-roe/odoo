/** @odoo-module **/
import { registry } from "@web/core/registry";

// White-label cleanup of the user menu: drop the "My Odoo.com Account" entry.
// This file is loaded after web's user_menu_items.js in the backend bundle,
// so the entry is guaranteed to be registered by the time we remove it.
const userMenu = registry.category("user_menuitems");
if (userMenu.contains("odoo_account")) {
    userMenu.remove("odoo_account");
}
