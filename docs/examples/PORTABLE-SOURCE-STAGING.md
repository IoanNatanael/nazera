# NZ666 — Instalare portabilă offline, fără înlocuirea versiunii anterioare

Acest utilitar **pregătește sursa verificată într-un folder nou**, nu
instalează dependențe și nu pornește produsul. Este o etapă de instalare
non-distructivă / update side-by-side. Profilurile, baza de date, secretele
și vechea versiune nu se migrează automat; START rămâne HOLD.

## O comandă (Linux / WSL, filesystem Linux local)

Folosește un checkout separat cu verificatorul NZ666 și descarcă din
livrare ZIP-ul canonic, manifestul extern și SHA-256 al manifestului
obținut independent (nu calcula hash-ul din manifestul pe care tocmai
l-ai primit și apoi pretinde că ai verificat sursa).

```sh
python -I -S -B /cale/verificator/tools/operator_rehearsal/stage_portable_source.py --archive /cale/pachet/NAZERA-source-preview.zip --manifest /cale/pachet/NAZERA-source-manifest.json --manifest-sha256 9440b58e4925275a8a96b7458ff112179f40a209b3ce7f0a270469b1f909639d --destination /cale/locala/NAZERA-preview-799
```

Înlocuiește căile cu cele reale. SHA-256 din exemplu este pentru **exact
pachetul anterior** commit `2d9678ca566f4babf9d2810e01cdf2b52e4b2904`,
tree `fc04f7f6914b9621e01f981d9ce3e0a4ae458da7`. Pentru o nouă versiune
folosește SHA-256 publicat independent pentru manifestul nou. Nu repina
automat. Acesta nu este certificat sau semnătură a editorului.

Părintele destinației trebuie să existe, să fie deținut de utilizator și
să nu fie accesibil altora pentru scriere. Folderul destinație **nu trebuie
să existe**, nici măcar gol. Nu selecta vechea instalare sau directoare
de profil, directoare partajate, UNC, mount Windows `/mnt/c`, drive de
rețea, symlink sau junction. Pe WSL folosește un folder din filesystemul
Linux local. Windows nativ rămâne HOLD pentru writer, netestat.

## Ce vei primi

- `STAGED_SOURCE_BYTES_MATCH`: folder nou, inventar exact și octeți
  recitiți prin verificatorul NZ613; fișiere 0600 și directoare 0700,
  fără biți executabili restaurați; exit 0.
- `HOLD_NO_DESTINATION_CREATED`: refuz înaintea creării folderului.
- `HOLD_PARTIAL_DESTINATION_RETAINED_NO_RETRY`: o încercare a creat
  folderul, dar nu este o instalare validă. Nu relansa din acel folder.
  Nu se șterge automat nimic și nu se reia peste el. Exit 3.

În toate cazurile `HOLD_CURRENT_START` și `operational_authority=false`.
Verificarea compară doar fișierele cu manifestul independent, nu acordă
permisiune de pornire și nu pretinde atomicitate în caz de crash sau
apărare contra unor procese ostile cu același UID.

## Protecții și dovada obținută

NZ613 furnizează parserul manifestului și readback-ul complet. ZIP-ul
acceptă exclusiv fișiere regulate canonice, inventar exact, fără nume
duplicate/collision casefold, traversal, extra fields, link-uri, arhive
multidisk/ZIP64 sau date suplimentare. Limite: 16 MiB arhivă, 8 MiB per
fișier, 64 MiB total, max. 2048 fișiere, raport de decompresie per fișier
≤128. Toate digesturile sunt verificate prin prima citire, **înainte de
crearea destinației**; apoi fișierele sunt scrise exclusiv cu descriptori
no-follow, O_EXCL și recitite independent. Orice ambiguitate rămâne HOLD;
nu există curățare distructivă sau suprascriere.

Testare reală în Linux non-root: 799/799 fișiere, 12.211.255 octeți, SHA
ZIP `3d48dbffe02445a87c6b9e5d43ea2932ee6f4edda2db62e3c3ac5c33b5d9681f`,
staging și readback PASS. Verificarea Windows nativă, pornirea, instalarea
de dependențe, conexiunile, cheile, plățile și profilurile reale nu au
fost accesate sau executate.
