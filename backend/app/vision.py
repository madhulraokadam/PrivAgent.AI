import cv2,numpy as np
def verify(data):
 a=np.frombuffer(data,np.uint8);im=cv2.imdecode(a,cv2.IMREAD_COLOR)
 if im is None:return False
 c=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
 return len(c.detectMultiScale(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),1.1,5,minSize=(80,80)))>0
