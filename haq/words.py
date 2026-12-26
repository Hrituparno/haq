"""Common words that are safe to keep in a report. Everything else is taken out, since it could be a name."""

WORDS = frozenset("""
a aa aaj aana aate aaya aaye aayega about above ac accept accepted account added adjusted advance after again ago
agreed airline ajio alert all allow am amazon amount amt an and any anyone apna apni app apply approve approved apps
apr april are arrive arrived arrives as ask at atm attached aug august aur autopay avl avoid axis back bal balance
bank banking banks be because been before behen being beneficiary beta bhai bhej bheje bhejiye bhim bigbasket bill bit
blinkit blocked bob boi bola book booking bookings both branch business but by call called calling came can canara
cancel cancellation cancelled canteen captured card cards care case cash cashback cashier's changed charge charged
charges check checked chemist cheque chuke claim cleared closed code collect come compensation complain complaint
complete completed confirm confirmed could cousin credit credited croma crore customer customs cut cylinder dale
damaged date days dear debit debited dec december decline declined deducted deduction delayed delivery dena denied
department departure deposit details di did didn't digit dikha din dinner disconnected disconnection dispensed diye do
done doodh double down download draw dt due dukandar each electricity eligible email ending ends enter even event exam
exchange executive expected expired extra fail failed fails failure fastag feb february federal fee first fix flight
flipkart for form forms fri friend friend's from full funds furniture galti gave gaya gaye get go goibibo gone google
got gpay groceries gst guaranteed guest hai hain half has hasn't have haven't hazaar hdfc he hello help her hi his ho
hold hotel hour hours house http https hum i icici id idfc if immediately imps in india indusind info initiated inr
insufficient irctc is issued it item jan january jaye jayega jiomart jul july jun june k ka kal kar karein karke karne
kat ke khate kindly kisi kiya kiye ko kotak lakh landed landlord last late le left lekin link linked liye ll loan
login low lucky machine madam made magar mail maine maintain make manager mandate mar march market may me medical
meesho meeting mein mene merchant mere mila mile milega mine minute minutes missing mistake mobikwik mon money month
months morning mother's mummy my myntra nahi name ne near neft netflix never new news night nikle no nobody not
nothing notice nov november now npci number nykaa oct october of officer official ola on one only open or order
order's orders otp our out over owe owed owes paas pahunche paid paisa paise par parcel part partial pay payee payment
paytm pe pending permission personal petrol phone phonepe picked pin placed plaza please pm pnb pnr policy portal
power problem process processed processing product progress promised pump put raha reach reached reaches ready receive
received recharge record ref reflect refund refunded refunding refunds refuses rejected release rent replied reply
report request requested resolved response restaurant retry return returned returning returns reversal reversed reward
ride roommate roommate's rrn rs rtgs rupaye rupee rupees said sakein salary sale same sat says sbi scan screen se
season second security seller send sender sent sep sept september server settle settled shall share she shipped shop
shortly should show showed showing shows side since sir sister slip sms so someone soon soundbox source speedpost
splitwise start started state statement status still stop store store's stuck submit subscription successful
successfully sun supply support swiggy taaki tailor tak take takes team tell terms tha thank thanks that the then they
third this though thousand through thru thu ticket time timed times to today toll tonight took total towards
transaction transfer transferred trf tried try tue tuition turant twice two txn u uber unable unblock uncle union unko
unsuccessful up update upi us user using uske usko utr value ve verify via waiter waiting wale wallet wallets wapas
waqt was we wed week weeks went were which will winner with withdrawal withdrawn within without won working would
wrong www year years yeh yes yesterday you your zepto zomato
refno rrn utr vpa failure success merchant autopay fastag toll sir madam
""".split())
