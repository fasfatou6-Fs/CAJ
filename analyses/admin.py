from django.contrib import admin
from .models import (
    DocumentPiece,
    DossierJuridique,
    ReferenceDocumentaire,
    ResultatAnalyse,
    SourceJuridique,
)

admin.site.register(DossierJuridique)
admin.site.register(DocumentPiece)
admin.site.register(SourceJuridique)
admin.site.register(ResultatAnalyse)
admin.site.register(ReferenceDocumentaire)
