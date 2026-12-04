# 組內共用材料：EHVC (NEVC-1.0) 實驗結果與發現

這份文件整理全組共用的實驗數據與觀察。簡報和每個人的報告都可以從這裡取材。

報告是每人一份，規格要求寫「簡報沒講到的發現與討論」和「學到的東西」。數據和圖可以共用。

所有數字都可以用 `scripts/` 重現，原始資料在 `results/` 和 `results/extra/`。

## 1. 實驗設定

| | HEVC | VVC | EHVC |
|---|---|---|---|
| 軟體 | HM-18.0 | VTM-24.0 | NEVC-1.0，commit `52a4c95` |
| 設定 | LDB，TA 提供的 cfg，未修改 | 同左 | 低延遲，只有第一幀是 I 幀，編碼器多看一幀，每 32 幀重置特徵（官方 `test.py` 預設值） |
| 碼率點 | QP 22/27/32（TA 數據）、37（我們跑的） | 同左 | checkpoint 內建的 4 個點 q0–q3 |

三支序列都是 1280×720、120 幀、8-bit 4:2:0：TestSeq1 Mobcal（50 fps）、TestSeq2 ParkRun（50 fps）、TestSeq3 FourPeople（60 fps）。

EHVC 是 RGB 模型。我們把 YUV 4:2:0 用雙線性插值升到 4:4:4，再用 BT.601 full-range 轉成 RGB 送進模型，解碼後轉回 YCbCr 算 Y-PSNR。碼率用實際寫出的位元流檔案大小計算。NEVC 原始碼沒有修改。

## 2. 主結果

EHVC 相對 anchor 的 Y-PSNR BD-rate（PCHIP；負值表示 EHVC 省碼率）：

| 序列 | 對 HEVC | 對 VVC | 重疊的 Y-PSNR 範圍 |
|---|---|---|---|
| TestSeq1 Mobcal | +105.56% | +256.81% | 34.69–37.19 dB |
| TestSeq2 ParkRun | +5.03% | +25.08% | 29.97–33.02 dB |
| TestSeq3 FourPeople | −26.33% | +5.32% | 40.25–42.50 dB（HEVC）、40.25–42.79 dB（VVC） |

完整的碼率與 PSNR 表在 `results/rd_data.csv`，RD 曲線在 `results/RD_*.png`。

解讀時要注意：EHVC 的四個點都落在高碼率端，BD-rate 只涵蓋 anchor PSNR 範圍的上段 27–35%（大約 QP 22–29）。QP 32、37 那一段沒有 EHVC 的數據可以比。

## 3. 可信度檢查

- 我們把 TA 的參考點重新編了一次，全部 18 個點（HM 9 個、VTM 9 個）碼率和 Y-PSNR 與 TA 數據完全相同。
- EHVC 預設設定完整跑了三次，12 個編碼的逐幀位元數和逐幀 Y-PSNR 三次都相同。
- 我們的 YUV driver 與官方 `test.py` 在前 17 幀比對：bpp 差 −0.38% 到 +0.18%，RGB-PSNR 差 +0.09 dB 以內。
- EHVC 的 Y-PSNR 用未捨入的浮點重建值計算，因為 HM/VTM 回報的是 10-bit 內部重建的 PSNR。若先捨入成 8-bit 再算，EHVC 會低 0.006–0.114 dB，TestSeq3 對 VVC 的 BD-rate 會從 +5.32% 變成 +9.35%。
- HM 解碼器輸出與編碼器重建畫面逐位元相同（TestSeq3 QP32 驗證）。

## 4. 額外實驗

### 4.1 換一個品質指標，結論會不會變

作業只看 Y-PSNR，但 EHVC 是在 RGB 上訓練的。我們讓 HM/VTM 輸出重建畫面，用同一套轉換算 RGB-PSNR、色度 PSNR、MS-SSIM，再各自算 BD-rate。

| 序列 | Anchor | Y-PSNR | U-PSNR | V-PSNR | YUV-PSNR (6:1:1) | RGB-PSNR | MS-SSIM(Y) |
|---|---|---|---|---|---|---|---|
| TestSeq1 | HEVC | +105.56% | +41.07% | −51.34% | +75.67% | +56.89% | +40.93% |
| TestSeq1 | VVC | +256.81% | +182.28% | +69.37% | +232.58% | +183.17% | +156.87% |
| TestSeq2 | HEVC | +5.03% | −50.05% | −41.22% | −1.76% | −3.04% | −30.71% |
| TestSeq2 | VVC | +25.08% | −31.36% | +56.63% | +21.95% | +16.83% | −18.37% |
| TestSeq3 | HEVC | −26.33% | −61.89% | 無重疊 | −37.75% | −36.05% | −28.29% |
| TestSeq3 | VVC | +5.32% | −35.00% | −54.15% | −7.33% | −5.47% | −1.77% |

觀察：

- EHVC 的色度品質明顯比較好。TestSeq3 的 V-PSNR 高到和 HEVC 的範圍完全不重疊，算不出 BD-rate。
- 把色度算進去之後，TestSeq3 上 EHVC 從輸 VVC 5% 變成贏 5–7%（YUV-PSNR、RGB-PSNR），MS-SSIM 也小贏 1.8%。
- TestSeq2 上 EHVC 對 HEVC 從 +5% 變成小贏（RGB-PSNR −3%），對 VVC 的差距從 +25% 縮到 +17%；用 MS-SSIM 則對兩者都贏（−31%、−18%）。
- TestSeq1 不管用哪個指標都輸，只是輸的幅度變小。所以「評測域不利」只能解釋一部分差距，TestSeq1 另有原因（見 4.2、4.3）。

RGB-PSNR 的計算方式對 anchor 稍微有利：參考 RGB 是從 4:2:0 升頻來的，4:2:0 編碼器天生就能表示這種訊號。

圖：`results/extra/RD_rgb_psnr.png`、`RD_msssim.png`、`RD_u_psnr.png`；全部數值在 `results/extra/all_metrics.csv`。

### 4.2 輸在 I 幀還是 P 幀

把第 0 幀（I 幀）和第 1–119 幀（P 幀）分開各算一次 Y-PSNR BD-rate：

| 序列 | Anchor | 只看 I 幀 | 只看 P 幀 | 全部 |
|---|---|---|---|---|
| TestSeq1 | HEVC | −5.87% | +178.52% | +105.56% |
| TestSeq1 | VVC | +12.12% | +540.70% | +256.81% |
| TestSeq2 | HEVC | −2.88% | +6.43% | +5.03% |
| TestSeq2 | VVC | +10.05% | +27.40% | +25.08% |
| TestSeq3 | HEVC | −27.51% | −19.64% | −26.33% |
| TestSeq3 | VVC | −5.16% | +18.06% | +5.32% |

EHVC 的畫面內編碼和 HEVC 相當或更好，和 VVC 差距在 ±12% 以內。TestSeq1 的大幅落後幾乎全部來自 P 幀。

位元分配也看得出差異。在相近品質下（約 35.5 dB），TestSeq1 上 VVC QP27 的 P 幀平均只花 I 幀的 0.76%，HEVC QP27 是 1.25%，EHVC q1 是 9.07%。傳統編碼器把位元集中在 I 幀，之後的幀幾乎免費；EHVC 每一幀都持續花位元。

### 4.3 合成運動測試：TestSeq1 為什麼這麼差

先前我們猜 TestSeq1 輸是因為「細紋理加次像素平移」。為了驗證，我們取 Mobcal 和 FourPeople 的第 0 幀，做成三種 512×320、120 幀的短片：完全靜止、每幀平移剛好 1 像素、每幀平移剛好 0.5 像素。

| 短片 | EHVC 對 HEVC | EHVC 對 VVC |
|---|---|---|
| Mobcal 靜止 | +294.49% | +344.88% |
| Mobcal 平移 1 像素 | +263.58% | +329.41% |
| Mobcal 平移 0.5 像素 | +178.84% | +280.00% |
| FourPeople 靜止 | +142.94% | +186.36% |
| FourPeople 平移 1 像素 | +123.87% | +174.54% |
| FourPeople 平移 0.5 像素 | +25.56% | +87.44% |

結果和原本的猜測相反：EHVC 相對最差的是完全靜止的畫面，次像素平移反而差距最小。次像素平移讓 HEVC 自己的碼率變成 3.6 倍（QP27：126 → 460 kbps），EHVC 受的影響比較小。

逐幀數據說明了原因（Mobcal 靜止短片）：

- HM QP27：I 幀 287,736 bits、37.65 dB，之後每幀約 130 bits，PSNR 完全不變。也就是一次把 I 幀編好，後面全部 skip。
- EHVC q1：I 幀 144,816 bits、只有 32.24 dB，之後靠 P 幀慢慢把品質補到約 35 dB，P 幀平均 5,573 bits。第 33 幀因為特徵重置，又多花 21,464 bits。

所以 EHVC 在高度可預測內容上吃虧的原因是：I 幀起始品質偏低、沒有等同 skip 的零成本模式、加上週期性特徵重置的額外開銷。這解釋了 TestSeq1（緩慢平移、背景幾乎可完全預測）為什麼輸最多。

限制：合成短片沒有雜訊，是傳統編碼器 skip 模式的最佳情況，真實影片的差距不會這麼極端。原始數據在 `results/extra/synthetic_motion.csv`。

### 4.4 論文設計在這三支序列上的效果

我們沒有重新訓練，只改推論時的設定，和預設設定比 Y-PSNR BD-rate。正值表示改了之後需要更多碼率，也就是原設計有幫助。

| 序列 | 關掉 lookahead | 關掉階層結構 | 不重置特徵 | intra period 32 | I 幀固定用 q3 | I 幀 q3 且不重置 |
|---|---|---|---|---|---|---|
| TestSeq1 | +0.17% | +86.76% | −16.97% | +55.13% | −4.23% | −18.35% |
| TestSeq2 | −0.34% | +5.21% | −2.39% | +5.13% | +0.38% | −1.93% |
| TestSeq3 | +1.02% | +89.04% | +1.45% | +39.34% | −2.01% | +0.30% |

觀察：

- **階層結構是最關鍵的設計**。關掉後 TestSeq1、TestSeq3 要多花將近九成碼率。但要注意，「關掉」的做法是把每一幀都當成階層位置 1 來編，模型沒有這樣訓練過，所以這個數字混合了「階層結構的價值」和「超出訓練分佈的損失」，不能直接當成論文消融的重現。
- **lookahead 在這三支序列上幾乎沒有作用**，差異在 ±1% 以內。
- **intra period −1 比 32 好很多**，TestSeq1 省 55%、TestSeq3 省 39%，符合論文強調長預測鏈的方向。
- **特徵重置是雙面刃**。不重置時 TestSeq1 省 17% 碼率，但 TestSeq3 出現品質漂移：q1 的後 29 幀比前 30 幀低 1.56 dB（預設設定只低 0.21 dB）。
- **提高 I 幀品質有小幅幫助**（TestSeq1 −4.2%、TestSeq3 −2.0%），和 4.3 的觀察一致。q3 那個點本來就用 q3 的 I 幀，所以只有三個點有變。

即使用最好的變體，TestSeq1 仍然大輸（不重置時對 HEVC +63.44%、對 VVC +176.59%），所以調推論設定救不回來。

圖：`results/extra/RD_ablation.png`；數值在 `results/extra/ablation.csv`。

### 4.5 逐幀行為

圖 `results/extra/per_frame.png` 把 EHVC q1 和品質最接近的 HEVC、VVC 點畫在一起。

- EHVC 的逐幀 PSNR 每 4 幀一個週期高低交替，就是論文說的階層品質結構。HM/VTM 的 LDB 是每 8 幀一個週期。
- 預設設定下 120 幀沒有明顯漂移。TestSeq1 後段反而比前段高約 1 dB（HEVC、VVC 也是，後段內容比較好編）；TestSeq3 後段低 0.2–0.3 dB，和 VVC QP22 的 0.18 dB 相近。
- TestSeq1 的位元圖可以直接看到 4.2 的現象：前 30 幀 VVC 多數幀不到 2 kbit（每 8 幀有一次尖峰），EHVC 多數幀是十到數百 kbit。

### 4.6 複雜度

| | 編碼（秒/幀） | 解碼（秒/幀） | 備註 |
|---|---|---|---|
| EHVC | 0.64 | 0.53 | RTX 3070，GPU 記憶體峰值 5.0 GB；參數量 I 幀模型 31.0 M、P 幀模型 20.4 M |
| HEVC (HM) | 4.4–18.4 | 未量測 | CPU 單執行緒 |
| VVC (VTM) | 8.0–186.5 | 未量測 | CPU 單執行緒 |

HM/VTM 的時間是在多個編碼同時跑的情況下量的，只能當量級參考。EHVC 編碼比 VTM 快一到兩個數量級，但解碼需要 GPU 且達不到即時（720p 約 2 fps）。

## 5. 我們沒有做的事

- 沒有重現論文自己的表格（HEVC B–E、UVG、MCL-JCV 資料集，RGB 評測）。論文宣稱的「比 DCVC-FM 省碼率」「RGB 域贏 VTM」我們沒有驗證。
- 沒有跑其他神經編碼器（DCVC-DC、DCVC-FM）當對照。
- 沒有重新訓練，4.4 的變體都只是推論時的設定改動。
- 沒有做主觀畫質比較。

## 7. 檔案索引

| 檔案 | 內容 |
|---|---|
| `README.md` | 重現步驟、版本、主結果 |
| `results/DATA.md` | 全部實驗數據總表：每個序列、編碼器、設定、碼率點的所有指標，以及各檔案與欄位說明 |
| `results/data/rate_points.csv` | 180 個碼率點的完整數據（做表格、畫圖用這個） |
| `results/data/per_frame.csv` | 21,600 幀的逐幀位元數、Y-PSNR、RGB-PSNR、MS-SSIM |
| `results/raw/` | 未處理的 HM/VTM 編碼 log 與 EHVC driver 輸出 |
| `results/rd_data.csv`、`bd_rate.csv`、`RD_*.png` | 主實驗 |
| `results/ehvc.json` | 主實驗 EHVC 逐幀位元與 PSNR |
| `results/extra/extra_report.md` | 額外實驗的完整表格（英文，由腳本產生） |
| `results/extra/all_metrics.csv` | 每個點的 Y/U/V/RGB-PSNR、MS-SSIM |
| `results/extra/bd_rate_metrics.csv` | 各指標的 BD-rate |
| `results/extra/ablation.csv`、`RD_ablation.png` | 變體實驗 |
| `results/extra/synthetic_motion.csv` | 合成運動測試 |
| `results/extra/per_frame.png` | 逐幀 PSNR 與位元 |
| `results/extra/anchor_metrics.json` | HM/VTM 逐幀數據 |
