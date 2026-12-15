"""Aegean positive Gaussian components, with local background and noise."""
from astropy.table import Table
from AegeanTools.source_finder import SourceFinder


def detect(path, args):
    sources = SourceFinder().find_sources_in_image(
        str(path), innerclip=args.sigma, outerclip=args.island,
        nonegative=True, cores=args.cores, progress=False)
    cols = ['ra', 'dec', 'peak_flux', 'local_rms', 'int_flux', 'a', 'b',
            'pa', 'flags', 'island', 'source']
    return Table({k: [getattr(s, k) for s in sources] for k in cols})


if __name__ == '__main__':
    from radio_common import run
    run('aegean', detect)

