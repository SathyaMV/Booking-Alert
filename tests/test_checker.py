from app.checker import find_theatres, load_config

PAGE = """
<html><body><header>Rakki RGB Laser 4K- Ambattur</header><main>
<h1>Avengers: Doomsday</h1>
<div><h3>GK Cinemas 4K Dolby Atmos, Porur, Chennai</h3><span>09:00 AM</span></div>
<div><h3>Rakki RGB Laser 4K- Ambattur</h3><span>10:00 AM</span></div>
<div><h3>Seven Screen's Cinemas, Kilambakkam, Chennai</h3><span>11:00 AM</span></div>
<h2>Frequently Asked Questions</h2>
<p>PVR PXL, XB Mall, Velachery, Chennai</p>
<p>Rakki EPIQ, Kilambakkam</p>
</main><footer>GK Gayathiri Cinemas A/C 4K, Maduranthakam</footer></body></html>
"""


def test_only_listed_theatres_match():
    _, theatres = load_config()
    found = find_theatres(PAGE, theatres)
    assert set(found) == {"gk-porur"}  # footer/FAQ/Ambattur/Seven Screens ignored


def test_each_theatre_matches_likely_names():
    _, theatres = load_config()
    t = {x.id: x for x in theatres}
    assert t["rakki-kilambakkam"].matches("Rakki EPIQ Cinemas, Kilambakkam, Chennai")
    assert not t["rakki-kilambakkam"].matches("Rakki RGB Laser 4K- Ambattur")
    assert t["v-epiq-sullurpeta"].matches("V Celluloids V EPIQ, PSR Nellore, Sullurpeta")
    assert t["pvr-xb-velachery"].matches("PVR PXL XB Mall, Velachery, Chennai")
    assert not t["pvr-xb-velachery"].matches("PVR Grand Mall, Velachery, Chennai")
    assert t["gk-porur"].matches("GK Cinemas, Porur")
    assert not t["gk-porur"].matches("GK Gayathiri Cinemas A/C 4K, Maduranthakam")
