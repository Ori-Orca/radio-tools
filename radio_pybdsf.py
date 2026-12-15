"""PyBDSF grouped sources, not the Gaussian component list."""
from astropy.table import Table
import bdsf
from astropy.io import fits


def detect(path, args):
    h = fits.getheader(path)
    freq = getattr(args,'freq_hz',None) or h.get('FREQ') or h.get('RESTFRQ') or h.get('RESTFREQ')
    options = {'frequency':float(freq)} if freq else {}
    img = bdsf.process_image(str(path), thresh='hard', thresh_pix=args.sigma,
                             thresh_isl=args.island, ncores=args.cores,
                             rms_map=True, quiet=True, output_all=False, **options)
    if img is None:
        raise RuntimeError("PyBDSF failed")
    rows = [(s.posn_sky_centroid[0], s.posn_sky_centroid[1], s.peak_flux_max,
             s.rms_isl, s.total_flux, s.source_id, s.island_id, s.code)
            for s in getattr(img, 'sources', [])]
    return Table(rows=rows, names=['ra','dec','peak_flux','local_rms','int_flux',
                    'source','island','s_code'], dtype=[float]*5+[int,int,'U3'])


if __name__ == '__main__':
    from radio_common import run
    run('pybdsf', detect)

