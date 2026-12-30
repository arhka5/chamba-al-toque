import build as B


def test_solo_se_abren_las_paginas_elegidas():
    assert len(B.ABIERTAS_A_GOOGLE) <= 3
    for path in B.ABIERTAS_A_GOOGLE:
        assert B.para_google(path, "listado.html")
        assert not B.para_google(path + "pagina/2/", "listado.html")
    assert not B.para_google("/oferta/analista-1/", "oferta.html")
    assert not B.para_google("/practicas/derecho/", "listado.html")
    assert not B.para_google("/entidad/poder-judicial/", "listado.html")
