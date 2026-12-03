"""Approximate projected dimensions with a 50 mm ArUco reference.
Controlled capture only: one dark fruit, matte white background, overhead view.
Never infers food safety, weight or commercial size class.
"""
import cv2
import numpy as np

MARKER_MM = 50.0
MARKER_ID = 7


def unavailable(reason):
    return {'status': 'NOT_MEASURED', 'reason': reason}


def measure(rgb):
    if not hasattr(cv2, 'aruco') or not hasattr(cv2.aruco, 'ArucoDetector'):
        return unavailable('OpenCV no dispone de ArUco compatible.')
    h0, w0 = rgb.shape[:2]
    scale = min(1.0, 1600 / max(h0, w0))
    if scale < 1:
        rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    h, w = rgb.shape[:2]
    sx, sy = w0 / w, h0 / h
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    corners, ids, _ = cv2.aruco.ArucoDetector(dictionary, params).detectMarkers(gray)
    if ids is None:
        return unavailable('No se detectó el marcador AgroIQ de 50 mm.')
    ids = np.asarray(ids).reshape(-1)
    if ids.size != 1 or int(ids[0]) != MARKER_ID:
        return unavailable('Usa únicamente el marcador AgroIQ ID 7.')
    marker = corners[0].reshape(4, 2)
    edges = np.roll(marker, -1, axis=0) - marker
    lengths = np.linalg.norm(edges, axis=1)
    if min(lengths) < 45 or max(lengths) / min(lengths) > 1.12:
        return unavailable('Marcador pequeño o inclinado. Acerca la cámara y toma la foto perpendicularmente.')
    cosines = np.abs(np.sum(edges * np.roll(edges, -1, axis=0), axis=1) / (lengths * np.roll(lengths, -1)))
    if max(cosines) > .15:
        return unavailable('Perspectiva excesiva. Coloca la cámara perpendicular al fondo.')
    # Foreground segmentation independent of YOLO's defect boxes.
    # Only intended for a uniform, light background with a darker fruit.
    border = np.concatenate([gray[:5,:].ravel(),gray[-5:,:].ravel(),gray[:,:5].ravel(),gray[:,-5:].ravel()])
    if np.percentile(border, 10) < 185 or np.std(border) > 24:
        return unavailable('Usa fondo blanco uniforme, sin sombras ni objetos en los bordes.')
    threshold = min(200, float(np.percentile(border, 25)) - 35)
    mask = (gray < threshold).astype(np.uint8) * 255
    marker_mask = np.zeros_like(mask)
    cv2.fillConvexPoly(marker_mask, np.rint(marker).astype(np.int32), 255)
    marker_mask = cv2.dilate(marker_mask, np.ones((15,15),np.uint8))
    mask[marker_mask > 0] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3,3),np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7,7),np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted([c for c in contours if cv2.contourArea(c) >= max(100, h*w*.008)], key=cv2.contourArea, reverse=True)
    if len(contours) != 1:
        return unavailable('No se aisló una sola fruta. Retira objetos y evita sombras.')
    contour = contours[0]
    x,y,bw,bh = cv2.boundingRect(contour)
    if x<5 or y<5 or x+bw>w-5 or y+bh>h-5:
        return unavailable('La fruta está cortada por el borde de la foto.')
    if np.any(marker_mask[contour[:,0,1], contour[:,0,0]]):
        return unavailable('Separa la fruta del marcador.')
    # Reject objects close to the marker exclusion area; avoid cut-off silhouettes.
    fruit_mask=np.zeros_like(mask)
    cv2.drawContours(fruit_mask,[contour],-1,255,cv2.FILLED)
    if np.any(cv2.dilate(fruit_mask,np.ones((7,7),np.uint8)) & marker_mask):
        return unavailable('Separa la fruta del marcador al menos unos centímetros.')
    rect = cv2.minAreaRect(contour)
    a,b = sorted(rect[1])
    area = cv2.contourArea(contour)
    if a <= 0 or b <= 0 or area/(a*b) < .55 or area/(a*b) > .92:
        return unavailable('Contorno poco fiable. Repite la captura con fondo blanco y luz uniforme.')
    px_mm = float(np.mean(lengths))/MARKER_MM
    diameter, length = a/px_mm, b/px_mm
    if not (25 <= diameter <= 150 and 40 <= length <= 230 and length/diameter <= 3.0):
        return unavailable('Dimensiones fuera del rango de comprobación del prototipo.')
    def points_original(points):
        return [[round(float(p[0]*sx),2),round(float(p[1]*sy),2)] for p in points]
    return {'status':'ESTIMATED', 'method':'ARUCO_50_MM_CONTOUR', 'markerId':MARKER_ID,
            'markerMm':MARKER_MM, 'diameterMm':round(diameter,1), 'lengthMm':round(length,1),
            'fruitBox':points_original(cv2.boxPoints(rect)), 'markerCorners':points_original(marker),
            'note':'Dimensiones proyectadas aproximadas; verificar con regla o calibrador.'}
