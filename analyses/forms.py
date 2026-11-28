from django import forms

from .models import SourceJuridique


class SourceJuridiqueForm(forms.ModelForm):
    class Meta:
        model = SourceJuridique
        fields = ["titre", "juridiction", "reference", "article", "contenu", "url", "version", "date_verification"]
        widgets = {
            "contenu": forms.Textarea(attrs={"rows": 6}),
            "date_verification": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }
        labels = {"date_verification": "Date de vérification"}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in self.fields.values():
            f.widget.attrs["class"] = "form-control"
