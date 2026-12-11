"""Real messages from a Floor One S7 Stretch, with the device id replaced."""
DID = '00000000-0000-0000-0000-000000000000/jnc954/NYBX'
CLIENT_ID = '00000000-0000-0000-0000-000000000000@jnc954/NYBX'

CFT_DOCKED = ('iot/atr/cft/' + DID + '/j',
              '{"selfclean_mode":3,"selfclean_process":1,"selfclean_progress":100,"selfclean_duration":214,'
              '"dry_duration":300,"selectmode":0,"cleanway":1,"wp":238,"wm":2,"dv":0,"bp":240,"msr":0,"vl":1,'
              '"vs":4,"e1":0,"e2":0,"e3":0}')
GCI_REPLY = ('iot/p2p/gci/' + DID + '/tinfoil/ecosys/1234/p/ZpB4/j',
             '{"selectmode":0,"cleanway":0,"msr":0,"vl":1,"wp":238,"wm":2,"selfclean_mode":3,"selfclean_process":1,'
             '"selfclean_progress":100,"selfclean_duration":214,"dry_duration":300,"dv":0,"bp":240,"msr":0,"vl":1,'
             '"vs":4,"e1":0,"e2":0,"e3":0}')
QUERYMODE_REPLY = ('iot/p2p/QueryMode/' + DID + '/tinfoil/ecosys/1234/p/hSm/j',
                   '{"cfg":[{"md":0},{"md":3,"vm":2,"wm":3},{"md":4,"vm":2,"wm":0},{"md":6,"vm":0,"wm":3,"em":0}]}')
UPLOAD_BATTERY = ('iot/atr/Upload/' + DID + '/j',
                  '{"tp":10201,"prm":[{"wm":3,"s":26,"con":1,"p":100,"v":28853,"c":45,"m":0,"t":13,"chv":66,'
                  '"rc":3596,"mng":0,"lt":33},{"wm":3,"s":26,"con":1,"p":97,"v":27935,"c":3307,"m":0,"t":13,'
                  '"chv":49,"rc":3596,"mng":0,"lt":33}]}')
SELFCLEAN_REMIND = ('iot/atr/SelfcleanRemind/' + DID + '/j', '{"sr":1}')
