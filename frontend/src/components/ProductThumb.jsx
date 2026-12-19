import { useState } from "react";
import { ImageOff } from "lucide-react";

import { resolveMediaUrl } from "../services/api";

/** Product image with a neutral placeholder when missing or broken. */
export default function ProductThumb({ src, alt, size = 48 }) {
  const resolved = resolveMediaUrl(src);
  const [failedSrc, setFailedSrc] = useState(null);
  const showImage = resolved && failedSrc !== resolved;

  return (
    <div className="thumb" style={{ width: size, height: size }}>
      {showImage ? (
        <img
          src={resolved}
          alt={alt}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailedSrc(resolved)}
        />
      ) : (
        <ImageOff size={Math.round(size * 0.4)} aria-label="No image" />
      )}
    </div>
  );
}
