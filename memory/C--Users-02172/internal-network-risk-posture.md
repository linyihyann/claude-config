---
name: internal-network-risk-posture
description: "Louis treats the 10.10.2.6 GitLab as internal-only and accepts credentials in chat; raise it once, then proceed"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 46f64087-aff9-416b-a76c-0d4ced038822
  modified: 2026-09-10T03:28:42.965Z
---

Louis 把 `10.10.2.6` 這台 GitLab 當成純公司內網,願意直接在對話裡貼 PAT,也決定沿用同一把憑證而不換掉(2026-09-10)。

**Why:** 他判斷過了,不是沒注意到。同一個提醒重複講會變成雜訊,而這份判斷是他的,不是我的。

**How to apply:** 憑證外露這類事**提一次就好**,他確認之後照做、不要再勸。但**事實面的後果還是要講**,那不是資安勸阻而是會不會斷掉:例如 PAT 到期會讓 CI 用完全一樣的方式靜默壞掉、個人 PAT 的影響範圍大於 project access token。輸出裡仍然不要印出憑證本身,暫存檔用完就刪。

相關:[[gitlab-access-over-ssh-on-d182]]、[[this-machine-is-d182]]
