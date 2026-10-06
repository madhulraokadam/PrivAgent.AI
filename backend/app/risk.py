from app.policies import policy
def assess(bank,amount):
 p=policy(bank);t=p['transfer_threshold'];limit=p['daily_limit']
 if amount<=0:raise ValueError('Amount must be positive')
 if amount>limit:return {'risk':'HIGH','authentication':'BIOMETRIC','required':True,'reason':'Exceeds daily limit','threshold':t,'blocked':True}
 if amount>t:return {'risk':'HIGH','authentication':'BIOMETRIC','required':True,'reason':'Above policy step-up threshold','threshold':t,'blocked':False}
 if amount>=t*.7:return {'risk':'MEDIUM','authentication':'CONFIRMATION','required':False,'reason':'Approaching policy threshold','threshold':t,'blocked':False}
 return {'risk':'LOW','authentication':'JWT','required':False,'reason':'Within normal policy range','threshold':t,'blocked':False}
