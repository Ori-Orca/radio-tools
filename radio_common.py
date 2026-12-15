"""Shared FITS preparation, WCS conversion, rendering and optional matching."""
import argparse
import tempfile
from pathlib import Path
import numpy as np
from astropy.io import fits
from astropy.table import Table
from astropy.coordinates import SkyCoord
from astropy.wcs import WCS
from scipy.ndimage import gaussian_filter
from PIL import Image, ImageDraw


def prepare(path, args, out, tmp):
    data, h = fits.getdata(path, header=True)
    w = WCS(h).celestial
    im = np.array(data.squeeze(), dtype=np.float32, order='C')
    if im.ndim != 2 or not w.has_celestial or w.has_distortion or w.wcs.ctype[0][:2]!='RA':
        raise ValueError('Need one undistorted RA/Dec plane, not a spectral cube')
    unit = h.get('BUNIT','').lower().replace(' ','')
    scale = {'jy/beam':1., 'mjy/beam':.001, 'ujy/beam':1e-6}.get(unit)
    if not scale or h.get('BUNIT','').strip().startswith('MJy'):
        raise ValueError('Expected Jy/beam, mJy/beam or uJy/beam')
    im *= scale
    if not np.isfinite(im).any():
        raise ValueError('No finite pixels')
    hdr = w.to_header()
    for key in ['OBJECT','BMAJ','BMIN','BPA','TELESCOP','RESTFRQ','RESTFREQ','FREQ','EQUINOX']:
        if key in h:
            hdr[key] = h[key]
    for i in range(3,h.get('NAXIS',2)+1):
        if h.get(f'CTYPE{i}','').startswith('FREQ'):
            from astropy.units import Unit
            hdr['FREQ'] = Unit(h.get(f'CUNIT{i}','Hz')).to('Hz', h[f'CRVAL{i}'])
    hdr['BUNIT']='Jy/beam'
    hdr.setdefault('BPA',0.)
    beam = np.array([hdr['BMAJ'],hdr['BMIN']])*3600.
    pix = w.proj_plane_pixel_scales()
    px = np.array([v.to_value('arcsec') for v in pix])
    if not np.all(np.isfinite(beam)) or min(beam)<=0:
        raise ValueError('Missing valid restoring beam')
    target = args.target
    if target is None and np.allclose(beam,6,atol=.001) and np.allclose(px,1.5):
        target = 20.
    if target and not np.allclose(beam,target):
        if target <= max(beam) or not np.allclose(beam,beam[0],rtol=.0001):
            raise ValueError('Smoothing needs a circular beam and a larger target. Use --target 0 for native detection.')
        step = args.stride or max(1,int(round(target/(4.4*max(px)))))
        if target < 2*step*max(px):
            raise ValueError('Stride would undersample target beam')
        kernel = np.sqrt(target**2-beam[0]**2)/(np.sqrt(8*np.log(2))*px[::-1])
        # Centre the sampled grid at an integer pixel near the reference point.
        start = np.rint(w.wcs.crpix-1).astype(int) % step
        if step==3 and np.allclose(px,1.5) and np.allclose(beam,6) and np.all(start==0):
            start[:] = 3  # LoTSS grid convention
        def blur(a):
            gaussian_filter(a,kernel,output=a,mode='constant',cval=0)
            return a[start[1]::step,start[0]::step].copy()
        good = np.isfinite(im)
        weight = blur(good.astype('f4'))
        im[~good]=0
        im = blur(im)
        im *= (target/beam[0])**2 / np.maximum(weight,1e-6)
        im[weight<.99] = np.nan
        if not np.isfinite(im).any():
            raise ValueError('Insufficient image coverage after smoothing')
        for i in (1,2):
            hdr[f'CDELT{i}'] *= step
            hdr[f'CRPIX{i}'] = (w.wcs.crpix[i-1]-1-start[i-1])/step+1
        hdr['BMAJ']=hdr['BMIN']=target/3600
        hdr.add_history(f'Gaussian {beam[0]:g} to {target:g} arcsec, stride {step}, Jy/beam corrected')
        dest = out/f'simulated-{target:g}as.fits'
        if dest.resolve()==path.resolve():
            raise ValueError('Output would replace input')
    else:
        dest = tmp/'native.fits'
    fits.writeto(dest, im, hdr, overwrite=True, checksum=True)
    return dest


def save(method, path, t, out, args):
    im,h=fits.getdata(path,header=True)
    w=WCS(h).celestial
    x,y=w.all_world2pix(t['ra'],t['dec'],0)
    t.rename_columns(['ra','dec'],['ra_deg','dec_deg'])
    t['x_fits'],t['y_fits']=x+1,y+1
    t['id']=np.arange(1,len(t)+1)
    t['peak_mJy_beam']=1000*t['peak_flux']
    t['rms_mJy_beam']=1000*t['local_rms']
    with np.errstate(divide='ignore',invalid='ignore'):
        t['snr_peak']=t['peak_flux']/t['local_rms']
    t.remove_columns(['peak_flux','local_rms'])
    t.write(out/(method+'.fits'),overwrite=True)
    t.write(out/(method+'.csv'),format='ascii.csv',overwrite=True)
    radius=h['BMAJ']*3600*1.5
    with (out/(method+'.reg')).open('w') as f:
        print('# Region file format: DS9 version 4.1\nglobal color=cyan\nicrs',file=f)
        for a,b in zip(t['ra_deg'],t['dec_deg']):
            if np.isfinite(a+b):
                print(f'circle({a:.8f},{b:.8f},{radius:g}")',file=f)
    vals=im[::3,::3]
    med=np.nanmedian(vals)
    rms=max(1e-15,1.4826*np.nanmedian(np.abs(vals-med)))
    z=np.arcsinh(np.nan_to_num((im-med)/(2*rms),nan=-1.))
    pic=Image.fromarray(np.clip(24+58*z,0,255).astype('uint8')[::-1]).convert('RGB')
    pic.save(out/'plain.png')
    pen=ImageDraw.Draw(pic)
    dx,dy=[radius/v.to_value('arcsec') for v in w.proj_plane_pixel_scales()]
    for u,v in zip(x,len(im)-1-y):
        if np.isfinite(u+v):
            pen.ellipse((u-dx,v-dy,u+dx,v+dy),outline='#39e5ff',width=1)
    pic.save(out/'circles.png')
    print(out,method,len(t),'detections',flush=True)
    if args.catalog:
        cat=Table.read(args.catalog,format='ascii.csv' if args.catalog.suffix.lower()=='.csv' else 'fits')
        ref=SkyCoord(cat['ra'],cat['dec'],unit='deg')
        valid=np.isfinite(t['ra_deg']+t['dec_deg'])
        t['nearest_name']=np.full(len(t),'',dtype='U128')
        t['distance_arcsec']=np.full(len(t),np.nan)
        if valid.any():
            co=SkyCoord(t['ra_deg'][valid],t['dec_deg'][valid],unit='deg')
            ix,sep,_=co.match_to_catalog_sky(ref)
            t['nearest_name'][valid]=cat['source_name'][ix]
            t['distance_arcsec'][valid]=sep.arcsec
        t['matched']=t['distance_arcsec']<=args.radius
        t.write(out/'nearest.csv',format='ascii.csv',overwrite=True)
        print('within',args.radius,'arcsec:',sum(t['matched']))


def run(method, detect):
    p=argparse.ArgumentParser(description=method+' radio continuum detector')
    p.add_argument('fits',type=Path,nargs='+',help='FITS paths or directories')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--target',type=float,help='arcsec, 0=native. Default: 6"/1.5" -> 20", otherwise native')
    p.add_argument('--stride',type=int,help='pixel step after smoothing')
    p.add_argument('--catalog',type=Path,help='reference CSV/FITS: source_name,ra,dec in degrees')
    p.add_argument('--radius',type=float,default=15.)
    p.add_argument('--sigma',type=float,default=5.)
    p.add_argument('--minarea',type=int,default=5,help='SEP only')
    p.add_argument('--island',type=float,default=3.,help='Aegean/PyBDSF only')
    p.add_argument('--cores',type=int,default=4)
    p.add_argument('--freq-hz',type=float,help='override PyBDSF frequency')
    a=p.parse_args()
    if min(a.cores,a.minarea,a.stride or 1)<1 or a.stride==0 or a.radius<=0 or a.sigma<=0 or (a.target or 0)<0 or not np.isfinite([a.radius,a.sigma,a.target or 0]).all():
        p.error('Invalid thresholds, stride or beam')
    if method!='sep' and not 0<a.island<=a.sigma:
        p.error('Require 0 < island <= sigma')
    paths=[]
    for f in a.fits:
        paths.extend(sorted(v for v in f.iterdir() if v.name.lower().endswith(('.fits','.fit','.fits.gz'))) if f.is_dir() else [f])
    if not paths or len({v.name for v in paths})!=len(paths):
        p.error('Supply one or more uniquely named input images')
    for path in paths:
        out=a.out/path.name if len(paths)>1 or a.fits[0].is_dir() else a.out
        if path.resolve() in [(out/(method+'.fits')).resolve(),(out/'nearest.csv').resolve()]:
            p.error('Choose a separate output directory')
        out.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as folder:
            prepared=prepare(path,a,out,Path(folder))
            save(method,prepared,detect(prepared,a),out,a)

