from gi.repository import Gdk, GdkPixbuf


def texture_of(pixbuf: GdkPixbuf.Pixbuf) -> Gdk.Texture:
    """A texture of the pixbuf's pixels, without Gdk.Texture.new_for_pixbuf,
    which GTK has deprecated."""
    memory = (
        Gdk.MemoryFormat.R8G8B8A8 if pixbuf.get_has_alpha() else Gdk.MemoryFormat.R8G8B8
    )
    return Gdk.MemoryTexture.new(
        pixbuf.get_width(),
        pixbuf.get_height(),
        memory,
        pixbuf.read_pixel_bytes(),
        pixbuf.get_rowstride(),
    )
