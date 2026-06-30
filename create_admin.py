# Create (or re-password) an admin user. Runs inside the Odoo shell.
# Usage:
#   docker compose exec odoo odoo shell -d gpi < create_admin.py

# Show existing users
users = env['res.users'].search([])
print("Found %d existing users:" % len(users))
for u in users:
    print("  ID: %d, Login: %s, Name: %s" % (u.id, u.login, u.name))

new_login = "admin@gpi.com"
new_password = "admin123"
new_name = "Administrator"

existing = env['res.users'].search([('login', '=', new_login)])
if existing:
    print("\nUser %s already exists! Updating password..." % new_login)
    existing.write({'password': new_password})
    print("Password updated for %s" % new_login)
else:
    admin_group = env.ref('base.group_system')
    user_group = env.ref('base.group_user')
    user = env['res.users'].create({
        'name': new_name,
        'login': new_login,
        'password': new_password,
        'groups_id': [(6, 0, [admin_group.id, user_group.id])],
    })
    print("\nCreated admin user: %s (ID: %d)" % (new_login, user.id))

env.cr.commit()
print("Changes committed successfully!")
print("\nYou can now log in with:")
print("  Email: %s" % new_login)
print("  Password: %s" % new_password)
