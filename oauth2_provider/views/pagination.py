from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.http import Http404

from ..settings import oauth2_settings


class ManagementPageMixin:
    """Bound management lists without counting every row or skipping over deleted rows."""

    def get_context_data(self, *, object_list=None, **kwargs):
        size = oauth2_settings.MANAGEMENT_PAGE_SIZE
        if size is None:
            return super().get_context_data(object_list=object_list, **kwargs)
        if type(size) is not int or size < 1:
            raise ImproperlyConfigured("MANAGEMENT_PAGE_SIZE must be a positive integer or None")

        rows = self.object_list if object_list is None else object_list
        after = self.request.GET.get("after")
        before = self.request.GET.get("before")
        if after is not None and before is not None:
            raise Http404("Choose one page direction")

        backwards = before is not None
        cursor = before if backwards else after
        if cursor is not None:
            try:
                boundary = rows.model._meta.pk.to_python(cursor)
                rows = rows.filter(pk__lt=boundary) if backwards else rows.filter(pk__gt=boundary)
            except (ValidationError, TypeError, ValueError, OverflowError) as exc:
                raise Http404("Invalid page boundary") from exc

        # Read one extra row to detect the end. Always display in ascending order.
        items = list(rows.order_by("-pk" if backwards else "pk")[:size + 1])
        more = len(items) > size
        items = items[:size]
        if backwards:
            items.reverse()

        context = super().get_context_data(object_list=items, **kwargs)
        if items:
            if after is not None or (backwards and more):
                context["previous_pk"] = str(items[0].pk)
            if before is not None or (not backwards and more):
                context["next_pk"] = str(items[-1].pk)
        elif cursor is not None:
            context["empty_page"] = True
        return context
