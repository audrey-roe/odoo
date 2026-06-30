# Reset the built-in admin password. Runs inside the Odoo shell.
# Usage:
#   docker compose exec odoo odoo shell -d gpi < reset_password.py

existing_admin = env['res.users'].search([('login', '=', 'admin')], limit=1)
if existing_admin:
    print("Found admin user: %s (ID: %d)" % (existing_admin.name, existing_admin.id))
    existing_admin.write({'password': 'admin123'})
    print("Password reset successfully!")
    print("\nLogin credentials:")
    print("  Email: admin")
    print("  Password: admin123")
else:
    print("Admin user not found!")

env.cr.commit()
print("\nChanges committed successfully!")
