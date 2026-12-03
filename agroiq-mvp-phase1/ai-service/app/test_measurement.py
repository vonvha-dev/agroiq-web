import unittest
import cv2
import numpy as np
from app.measurement import measure


def scene():
    image=np.full((800,1000,3),255,np.uint8)
    dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    marker=cv2.aruco.generateImageMarker(dictionary,7,200)
    image[100:300,100:300]=cv2.cvtColor(marker,cv2.COLOR_GRAY2RGB)
    # Synthetic ellipse: 4 px/mm, expected minor 60 mm, major 100 mm.
    cv2.ellipse(image,(650,430),(120,200),0,0,360,(45,85,35),-1)
    return image


class MeasurementTests(unittest.TestCase):
    def test_known_dimensions(self):
        result=measure(scene())
        self.assertEqual(result['status'],'ESTIMATED',result)
        self.assertAlmostEqual(result['diameterMm'],60,delta=1)
        self.assertAlmostEqual(result['lengthMm'],100,delta=1)
    def test_no_marker(self):
        image=scene(); image[90:310,90:310]=255
        self.assertEqual(measure(image)['status'],'NOT_MEASURED')
    def test_no_fruit(self):
        image=scene(); image[:,400:]=255
        self.assertEqual(measure(image)['status'],'NOT_MEASURED')
    def test_multiple_fruits(self):
        image=scene(); cv2.circle(image,(200,550),85,(45,85,35),-1)
        self.assertEqual(measure(image)['status'],'NOT_MEASURED')
    def test_bad_background(self):
        image=scene(); image[:10]=20
        self.assertEqual(measure(image)['status'],'NOT_MEASURED')
    def test_wrong_marker(self):
        image=scene(); d=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        image[100:300,100:300]=cv2.cvtColor(cv2.aruco.generateImageMarker(d,8,200),cv2.COLOR_GRAY2RGB)
        self.assertEqual(measure(image)['status'],'NOT_MEASURED')

if __name__=='__main__': unittest.main()
