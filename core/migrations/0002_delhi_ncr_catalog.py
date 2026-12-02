from django.db import migrations


def add_catalog(apps, schema_editor):
    Location = apps.get_model("core", "Location")
    Amenity = apps.get_model("listings", "Amenity")
    locations = {
        "New Delhi": ["Saket", "Hauz Khas", "Greater Kailash", "Lajpat Nagar", "Dwarka"],
        "Gurugram": ["DLF Phase 3", "Sector 43", "Sector 56", "Sohna Road"],
        "Noida": ["Sector 18", "Sector 62", "Sector 137"],
        "Ghaziabad": ["Indirapuram", "Vaishali"],
        "Faridabad": ["Sector 15", "Sector 21C"],
    }
    for city, localities in locations.items():
        for locality in localities:
            Location.objects.get_or_create(city=city, locality=locality)
    for name in ["Air conditioning", "Kitchen access", "Parking", "Power backup", "Washing machine", "Wi-Fi"]:
        Amenity.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial"), ("listings", "0001_initial")]
    operations = [migrations.RunPython(add_catalog, migrations.RunPython.noop)]
