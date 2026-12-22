/**
 * Kompres & resize foto struk di browser sebelum diupload ke /api/receipt/parse.
 * Mencegah payload base64 membengkak (penyebab umum HTTP 502 / timeout di proxy).
 */
export async function compressReceiptImage(file, options = {}) {
  const maxDim = options.maxDim ?? 1280;
  const quality = options.quality ?? 0.8;
  const skipUnderBytes = options.skipUnderBytes ?? 300 * 1024;

  // Sudah cukup kecil dan format aman -> kirim apa adanya.
  if (file.size <= skipUnderBytes && (file.type === 'image/jpeg' || file.type === 'image/webp')) {
    return file;
  }

  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const img = new Image();

    img.onload = () => {
      try {
        URL.revokeObjectURL(url);
        let { width, height } = img;
        if (width > maxDim || height > maxDim) {
          const scale = maxDim / Math.max(width, height);
          width = Math.max(1, Math.round(width * scale));
          height = Math.max(1, Math.round(height * scale));
        }

        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        if (!ctx) {
          resolve(file);
          return;
        }
        // Latar putih untuk PNG transparan agar tetap terbaca jelas saat jadi JPEG.
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, width, height);
        ctx.drawImage(img, 0, 0, width, height);

        canvas.toBlob(
          (blob) => {
            if (!blob || blob.size >= file.size) {
              resolve(file);
              return;
            }
            const baseName = (file.name || 'struk').replace(/\.[^.]+$/, '') || 'struk';
            resolve(new File([blob], `${baseName}.jpg`, { type: 'image/jpeg' }));
          },
          'image/jpeg',
          quality,
        );
      } catch {
        resolve(file);
      }
    };

    img.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(file);
    };

    img.src = url;
  });
}
