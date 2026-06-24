import os
import glob

os.system('modprobe w1-gpio')
os.system('modprobe w1-therm')

temperatura=0
temperatura1=0

carpeta_sensor=glob.glob('/sys/bus/w1/devices/'+'28*')[0]
carpeta_sensor1=glob.glob('/sys/bus/w1/devices/'+'28*')[1]
#print(carpeta_sensor)

fsensor=open(carpeta_sensor + '/w1_slave', "r")
linsensor=fsensor.readlines()
fsensor.close()

fsensor1=open(carpeta_sensor1 + '/w1_slave', "r")
linsensor1=fsensor1.readlines()
fsensor1.close()
#print (linsensor)

postemp=linsensor[1].find('t=')
postemp1=linsensor1[1].find('t=')
#print (postemp)

if postemp != -1:
    
        strtemp= linsensor[1][postemp+2:]
        
        temperatura=float(strtemp)/1000
        
if postemp1 != -1:
    
        strtemp1= linsensor1[1][postemp1+2:]
        
        temperatura1=float(strtemp1)/1000
        
        print(temperatura)
        print(temperatura1)