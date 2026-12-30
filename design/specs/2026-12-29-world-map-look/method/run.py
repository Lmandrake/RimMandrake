import sys; from compose import *; import looks
shot,k,out=sys.argv[1:4]; L=looks.get(k); im,g=composite(shot,L); cv2.imwrite(out,np.clip(im,0,255).astype(np.uint8)); print(out,'tile px',g['tpx'],'ta',g['ta'],'sun',sun2d(g))
