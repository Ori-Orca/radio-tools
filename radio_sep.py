"""SEP blind detection on radio FITS images."""
import numpy as np
import sep
from astropy.io import fits
from astropy.table import Table
from astropy.wcs import WCS
from scipy.ndimage import binary_erosion


def detect(path, args):
    image, header = fits.getdata(path, header=True)
    bad = ~np.isfinite(image)
    work = np.ascontiguousarray(image * 1000, dtype=np.float32)
    work[bad] = 0
    bg = sep.Background(work, mask=bad, bw=64, bh=64, fw=3, fh=3)
    rms = bg.rms()
    work -= bg.back()
    mask = ~binary_erosion(~bad, iterations=5) | (rms <= 0) | ~np.isfinite(rms)
    rms[mask] = bg.globalrms
    obj = sep.extract(work, args.sigma, err=rms, mask=mask, minarea=args.minarea,
                      filter_kernel=None, deblend_nthresh=32, deblend_cont=.005)
    ra, dec = WCS(header).celestial.all_pix2world(obj['x'], obj['y'], 0)
    t = Table(dict(ra=ra, dec=dec, peak_flux=obj['peak']/1000,
                   local_rms=rms[obj['ypeak'],obj['xpeak']]/1000))
    for k in ['npix','a','b','theta','flag']:
        t[k] = obj[k]
    return t


if __name__ == '__main__':
    from radio_common import run
    run('sep', detect)

