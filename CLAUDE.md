# CLAUDE.md

Bu projenin tüm kuralları, mimarisi, özellik listesi ve fazları `AGENTS.md` dosyasındadır (farklı ajanlar kullanan ekip üyeleri için ortak kaynak). Aşağıdaki satır onu otomatik olarak içe aktarır:

@AGENTS.md

## Claude Code'a özel notlar

- Büyük bir faza başlarken önce bir görev listesi (todo) oluştur ve ilerledikçe işaretle.
- Her alt adım sonunda `AGENTS.md` Bölüm 8'deki doğrulama komutlarını çalıştır.
- `git push` yapma; faz sonunda commit at ve kullanıcıya rapor ver.
- Kalıcı bir kural değişikliği gerekirse `CLAUDE.md`'ye değil, `AGENTS.md`'ye yaz.
