from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.http import Http404
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from oauth2_provider.models import get_access_token_model, get_application_model
from oauth2_provider.settings import oauth2_settings
from oauth2_provider.views import ApplicationList, AuthorizedTokensListView


@patch.object(oauth2_settings, "MANAGEMENT_PAGE_SIZE", 2, create=True)
class ManagementPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create(username="list-user")
        apps = []
        for i in range(5):
            apps.append(get_application_model().objects.create(user=cls.user, name="App %d" % i))
        cls.apps = apps
        cls.entries = get_access_token_model().objects.bulk_create([
            get_access_token_model()(application=app, user=cls.user, token="fixture-%d" % i,
                                     scope="read", expires=timezone.now() + timedelta(days=1))
            for i, app in enumerate(apps)
        ])

    def page(self, view, **params):
        request = RequestFactory().get("/", params)
        request.user = self.user
        with self.assertNumQueries(1) as queries:
            response = view.as_view()(request)
            response.render()
        sql = queries.captured_queries[0]["sql"].upper()
        self.assertNotIn("COUNT(", sql)
        self.assertNotIn("OFFSET", sql)
        return response

    def test_both_lists_in_both_directions(self):
        for view, key, items in (
            (ApplicationList, "applications", self.apps),
            (AuthorizedTokensListView, "authorized_tokens", self.entries),
        ):
            with self.subTest(view=view):
                first = self.page(view, tag=["a", "b"])
                self.assertEqual(first.context_data[key], items[:2])
                self.assertContains(first, 'rel="next"')
                self.assertContains(first, "tag=a&amp;tag=b&amp;after=%s" % items[1].pk)
                self.assertNotContains(first, 'rel="prev"')
                middle = self.page(view, after=first.context_data["next_pk"])
                self.assertEqual(middle.context_data[key], items[2:4])
                self.assertContains(middle, 'rel="prev"')
                last = self.page(view, after=middle.context_data["next_pk"])
                self.assertEqual(last.context_data[key], items[4:])
                self.assertNotContains(last, 'rel="next"')
                back = self.page(view, before=last.context_data["previous_pk"])
                self.assertEqual(back.context_data[key], items[2:4])
                start = self.page(view, before=back.context_data["previous_pk"])
                self.assertEqual(start.context_data[key], items[:2])
                self.assertNotContains(start, 'rel="prev"')
                if view is AuthorizedTokensListView:
                    self.assertContains(last, reverse("oauth2_provider:authorized-token-delete",
                                                      args=[items[-1].pk]))
                    self.assertContains(last, "Reading scope")

    def test_removing_page_boundary_does_not_skip_the_next_item(self):
        boundary = self.page(ApplicationList).context_data["next_pk"]
        self.apps[1].delete()
        page = self.page(ApplicationList, after=boundary)
        self.assertEqual(page.context_data["applications"], self.apps[2:4])

    def test_exact_boundary_and_stale_link(self):
        page = self.page(ApplicationList, after=self.apps[2].pk)
        self.assertNotContains(page, 'rel="next"')
        stale = self.page(ApplicationList, after=self.apps[-1].pk)
        self.assertContains(stale, "Return to first page")
        self.assertNotContains(stale, "No applications defined")

    def test_invalid_cursor(self):
        for params in ({"after": "wrong"}, {"before": ""}, {"after": "2", "before": "3"}):
            request = RequestFactory().get("/", params)
            request.user = self.user
            with self.assertRaises(Http404):
                ApplicationList.as_view()(request)

    def test_invalid_page_size(self):
        request = RequestFactory().get("/")
        request.user = self.user
        for size in (0, -1, True, "2"):
            with patch.object(oauth2_settings, "MANAGEMENT_PAGE_SIZE", size):
                with self.assertRaises(ImproperlyConfigured):
                    ApplicationList.as_view()(request)

    def test_disabled_preserves_full_queryset(self):
        with patch.object(oauth2_settings, "MANAGEMENT_PAGE_SIZE", None):
            page = self.page(ApplicationList, after="ignored")
            self.assertCountEqual(page.context_data["applications"], self.apps)
            self.assertNotContains(page, 'rel="next"')
