def post_init_hook(env):
    """Let the administrator who installs Panda use it straight away (runs once, at install)."""
    admin = env.ref('base.user_admin', raise_if_not_found=False)
    manager = env.ref('panda_laundry.group_panda_manager', raise_if_not_found=False)
    if admin and manager:
        field = 'group_ids' if 'group_ids' in admin._fields else 'groups_id'  # renamed in Odoo 19
        admin.write({field: [(4, manager.id)]})
