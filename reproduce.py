"""Offline end-to-end test and LoTSS P17 reference experiment."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from astropy.io import fits
from astropy.table import Table
from astropy.wcs import WCS

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
BASE = 'https://www.lofar-surveys.org/public/DR2/'
DATA = Path('data')
HI = DATA/'LoTSS-DR2-P17.fits'
LO = DATA/'P17-official-20as.fits'
REF = DATA/'P17-reference.csv'
METHODS = ('sep', 'aegean', 'pybdsf')


def sha(path, offset=0, length=None):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        f.seek(offset)
        while length is None or length:
            b = f.read(min(length, 1048576) if length else 1048576)
            if not b:
                break
            digest.update(b)
            if length is not None:
                length -= len(b)
    return digest.hexdigest()


def fetch(name, url, expected, interval=None):
    if not name.exists():
        part = name.with_suffix(name.suffix+'.part')
        cmd = ['curl', '-fLsS', '--retry', '4', '--connect-timeout', '30']
        if interval:
            start, size = interval
            cmd += ['--range', f'{start}-{start+size-1}', '--max-filesize', str(size)]
        else:
            cmd += ['--continue-at', '-']
        print('Downloading', name, flush=True)
        subprocess.run(cmd + ['-o', str(part), BASE+url], check=True)
        if sha(part) != expected:
            raise ValueError(f'Checksum mismatch: {part}. Check the release and partial file.')
        part.rename(name)
    elif sha(name) != expected:
        raise ValueError(f'Unexpected existing file: {name}. Move it aside before retrying.')


def prepare():
    DATA.mkdir(exist_ok=True)
    fetch(LO, 'mosaics/P17/low-mosaic-blanked.fits',
          'c449ae31ecc8871184f7e124254ad2f5f1477f5c300c0d9577c59347c178bb15')
    fetch(HI, 'mosaics/P17/mosaic-blanked.fits',
          '1470f9a8ddd8a36c8d5752bd5c0408219b0a1fd73c231c27662337544ee6bed2')
    # Only the RA-sorted rows covering this field in the pinned v1.2 catalogue.
    url = 'catalogues/combined-release-v1.2-LM_opt_mass.fits'
    head, width, first, last = 69120, 944, 1774382, 1957518
    size = (last-first)*width
    digest = 'af33d0be60d17c7f8ac58be5177f19b20477436a63ff54211fb27e45cea3ca82'
    tmp = DATA/'P17-vac-slice.fits'
    if not tmp.exists():
        header, rows = DATA/'vac.header', DATA/'vac.rows'
        fetch(header, url, '39f8a3f1cad273f1c7d79875ac95c41a24a5185eeb207e1c2c422504d4cec761',
              (0, head))
        fetch(rows, url, digest, (head+first*width, size))
        with header.open('rb') as f:
            primary = fits.Header.fromfile(f)
            h = fits.Header.fromfile(f)
        h['NAXIS2'] = last-first
        for key in ('CHECKSUM', 'DATASUM'):
            h.remove(key, ignore_missing=True)
        with tmp.open('xb') as f:
            f.write(primary.tostring().encode('ascii'))
            f.write(h.tostring().encode('ascii'))
            if f.tell() != head:
                raise ValueError('Unexpected FITS header length')
            with rows.open('rb') as src:
                for chunk in iter(lambda: src.read(1048576), b''):
                    f.write(chunk)
            f.write(bytes(-f.tell() % 2880))
    if sha(tmp, head, size) != digest:
        raise ValueError(f'Invalid catalogue slice: {tmp}')
    im, hdr = fits.getdata(HI, header=True)
    cat = fits.getdata(tmp, 1)
    ra, dec = cat['RA'], cat['DEC']
    x, y = np.rint(WCS(hdr).celestial.all_world2pix(ra, dec, 0)).astype(int)
    keep = (x>=0) & (x<im.shape[1]) & (y>=0) & (y<im.shape[0])
    keep[keep] = np.isfinite(im[y[keep], x[keep]])
    t = Table(dict(source_name=cat['Source_Name'][keep], ra=ra[keep], dec=dec[keep]))
    if len(t) != 10456 or len(set(t['source_name'])) != len(t):
        raise ValueError('Unexpected P17 reference population')
    t.sort('source_name')
    t.write(REF, format='ascii.csv', overwrite=True)
    print(REF, len(t), 'unique sources')


def smoke():
    # Test the same three executable paths as a full experiment, without downloads.
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        w = WCS(naxis=2)
        w.wcs.ctype = ['RA---SIN','DEC--SIN']
        w.wcs.crval = [180., 45.]
        w.wcs.crpix = [200., 150.]
        w.wcs.cdelt = [-2/3600, 2/3600]
        h = w.to_header()
        h.update(BUNIT='mJy/beam', BMAJ=9/3600, BMIN=9/3600, BPA=0., RESTFRQ=144e6)
        y, x = np.indices((300,400))
        im = np.random.default_rng(11).normal(0,.05,x.shape)
        im += 4*np.exp(-.5*((x-190)**2+(y-148)**2)/1.92**2)
        fits.writeto(d/'test.fits', im.astype('f4'), h)
        ra, dec = w.all_pix2world(190,148,0)
        (d/'ref.csv').write_text(f'source_name,ra,dec\ntest,{ra},{dec}\n')
        subprocess.run(['bash','run_all.sh',d/'test.fits',d/'out','--target','0',
                        '--cores','1','--catalog',d/'ref.csv'], check=True)
        for m in METHODS:
            out = d/'out'/m
            t = Table.read(out/(m+'.fits'))
            dist = np.hypot(t['x_fits']-191,t['y_fits']-149)
            with (out/'nearest.csv').open() as f:
                matches = list(csv.DictReader(f))
            if len(t)!=1 or not dist[0]<1 or matches[0]['matched']!='True':
                raise RuntimeError(f'{m}: unexpected detection or coordinate')
            for file in ('circles.png','plain.png',m+'.csv',m+'.reg'):
                if not (out/file).stat().st_size:
                    raise RuntimeError(f'{m}: empty {file}')
            print(f'PASS {m}: {dist[0]:.4f} pixel')


def experiment(out, cores):
    prepare()
    if out.exists():
        raise FileExistsError(f'Use a new --out directory: {out}')
    out.mkdir(parents=True)
    subprocess.run([sys.executable,'radio_sep.py',HI,'--target','20','--stride','3',
                    '--out',out/'preparation'],check=True)
    with (out/'summary.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['image','method','detections','within_15arcsec'])
        for key,path in [('official',LO),('simulated',out/'preparation/simulated-20as.fits')]:
            with (out/(key+'.log')).open('w') as log:
                print('Running',key,'see',log.name,flush=True)
                subprocess.run(['bash','run_all.sh',path,out/key,'--target','0','--cores',
                                str(cores),'--catalog',REF,'--radius','15'],check=True,
                               stdout=log,stderr=subprocess.STDOUT)
            for method in METHODS:
                with (out/key/method/'nearest.csv').open() as src:
                    rows=list(csv.DictReader(src))
                counts=[key,method,len(rows),sum(r['matched']=='True' for r in rows)]
                writer.writerow(counts)
                f.flush()
                print(*counts,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['smoke','prepare','p17'])
    p.add_argument('--cores',type=int,default=6)
    p.add_argument('--out',type=Path,default=Path('results/p17'))
    args=p.parse_args()
    if args.mode=='smoke':
        smoke()
    elif args.mode=='prepare':
        prepare()
    else:
        experiment(args.out,args.cores)
