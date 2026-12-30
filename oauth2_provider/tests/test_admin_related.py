from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.contrib.admin.widgets import ForeignKeyRawIdWidget
from django.test import RequestFactory, TestCase

from oauth2_provider.models import AccessToken, Grant, RefreshToken, get_application_model


class RelatedAdminTest(TestCase):
    def setUp(self):
        self.request = RequestFactory().get('/admin/')
        self.request.user = get_user_model()(is_staff=True, is_superuser=True)

    def test_empty_relation_widgets_do_not_enumerate_choices(self):
        for model in (Grant, AccessToken, RefreshToken):
            form = admin.site._registry[model].get_form(self.request)()
            fields = ['user', 'application']
            if model is RefreshToken:
                fields.append('access_token')
            for field in fields:
                with self.subTest(model=model, field=field):
                    self.assertIsInstance(form.fields[field].widget, ForeignKeyRawIdWidget)
                    with self.assertNumQueries(0):
                        html = str(form[field])
                    self.assertNotIn('<select', html)

    def test_application_admin_keeps_existing_user_lookup(self):
        self.assertEqual(admin.site._registry[get_application_model()].raw_id_fields, ('user',))

    def test_application_selection_uses_the_existing_model_field(self):

        user = get_user_model().objects.create(username='admin-fixture')
        application = get_application_model().objects.create(user=user, name='Example')
        for model in (Grant, AccessToken, RefreshToken):
            with self.subTest(model=model):
                form = admin.site._registry[model].get_form(self.request)()
                field = form.fields['application']
                self.assertEqual(field.clean(str(application.pk)), application)
                with self.assertRaises(ValidationError):
                    field.clean('')
                with self.assertRaises(ValidationError):
                    field.clean(str(application.pk + 1))
                form.initial['application'] = application.pk
                with self.assertNumQueries(1):
                    self.assertIn('Example', str(form['application']))
