from odoo.tests import Form, TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestPandaViews(TransactionCase):

    def test_all_views_render(self):
        for model, types in {
            'panda.order': ['form', 'list', 'kanban', 'search'], 'panda.service': ['form', 'list'],
            'panda.rider': ['form', 'list'], 'panda.branch': ['form', 'list'], 'panda.machine': ['list'],
            'res.partner': ['form'],
        }.items():
            for vtype in types:
                with self.subTest(model=model, view=vtype):
                    self.assertTrue(self.env[model].get_view(view_type=vtype)['arch'])

    def test_order_form_onchange_and_save(self):
        partner = self.env['res.partner'].create({'name': 'Form Customer'})
        svc = self.env.ref('panda_laundry.svc_wash_fold')
        with Form(self.env['panda.order']) as f:
            f.partner_id = partner
            f.pickup_address = '4 Form Rd'
            with f.line_ids.new() as line:
                line.service_id = svc
                line.qty = 2
        order = f.record
        self.assertEqual(order.line_ids.price_unit, 1200)      # filled by the onchange
        self.assertEqual(order.amount_items, 2400)

    def test_menus_and_actions(self):
        root = self.env.ref('panda_laundry.menu_panda_root')
        names = set(self.env['ir.ui.menu'].search([('id', 'child_of', root.id)]).mapped('name'))
        self.assertTrue({'Orders', 'Riders', 'Branches', 'Services & Pricing', 'Machines'} <= names)
