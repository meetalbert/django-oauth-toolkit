from django.contrib import admin

from .models import Grant, AccessToken, RefreshToken, get_application_model


class RawIDAdmin(admin.ModelAdmin):
    raw_id_fields = ('user',)


class ApplicationRelatedAdmin(RawIDAdmin):
    raw_id_fields = RawIDAdmin.raw_id_fields + ('application',)


class RefreshTokenAdmin(ApplicationRelatedAdmin):
    raw_id_fields = ApplicationRelatedAdmin.raw_id_fields + ('access_token',)


Application = get_application_model()

admin.site.register(Application, RawIDAdmin)
admin.site.register(Grant, ApplicationRelatedAdmin)
admin.site.register(AccessToken, ApplicationRelatedAdmin)
admin.site.register(RefreshToken, RefreshTokenAdmin)
