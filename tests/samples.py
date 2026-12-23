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
# End of a cleaning (3 min) and of the self-clean after it, with the running totals sent just before each
DCS1_AFTER_CLEANING = ('iot/atr/dcs1/' + DID + '/j',
                       '{"sctx":"43","sstx":"903C","dctx":"F2","dstx":"16382","sdstx":"28B2","hdstx":"3A5"}')
DCS2_CLEANING = ('iot/atr/dcs2/' + DID + '/j',
                 '{"ssx":"0","dsx":"AF","m3dx":"0","m4dx":"0","m0dx":"AF","m6dx":"0","l0dx":"AF","l1dx":"0",'
                 '"sdsx":"24","hdsx":"0","wl0dx":"A5","wl1dx":"0","lft":178,"rlm":0,"rrm":0,"bpst":100,"bp":95,'
                 '"btst":12}')
DCS1_AFTER_SELF_CLEAN = ('iot/atr/dcs1/' + DID + '/j',
                         '{"sctx":"44","sstx":"9246","dctx":"F2","dstx":"16595","sdstx":"28C5","hdstx":"3A6"}')
DCS2_SELF_CLEAN = ('iot/atr/dcs2/' + DID + '/j',
                   '{"ssx":"20A","dsx":"20A","m3dx":"0","m4dx":"0","m0dx":"0","m6dx":"0","l0dx":"FC","l1dx":"1",'
                   '"sdsx":"13","hdsx":"1","wl0dx":"0","wl1dx":"0","lft":12,"rlm":0,"rrm":0,"bpst":95,"bp":80,'
                   '"btst":15}')
SELFCLEAN_STARTED = ('iot/atr/SelfcleanRemind/' + DID + '/j', '{"sr":0}')
