'use client';

import { Camera } from 'lucide-react';
import { useRef } from 'react';

import { useProfilePhotoRemove, useProfilePhotoUpload } from '@/api';
import { Button } from '@/components/ui/Button';
import { useApiMutation } from '@/lib/api/mutation';
import { formatFileSize } from '@/lib/format';
import { showToast } from '@/lib/toast';

// The API checks the bytes themselves; this only spares a pointless upload.
const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

interface PhotoButtonsProps {
  hasPhoto: boolean;
  maxBytes: number;
}

/** Change or remove the profile photo. Each takes effect at once, apart from the form. */
export function PhotoButtons({ hasPhoto, maxBytes }: PhotoButtonsProps) {
  const input = useRef<HTMLInputElement>(null);
  const upload = useApiMutation(useProfilePhotoUpload, { successMessage: 'Photo updated' });
  const remove = useApiMutation(useProfilePhotoRemove, { successMessage: 'Photo removed' });

  const choose = (file: File | undefined) => {
    if (!file) return;
    if (!PHOTO_TYPES.includes(file.type)) {
      showToast({ variant: 'error', title: 'Choose a JPG, PNG or WebP photo.' });
    } else if (file.size > maxBytes) {
      showToast({
        variant: 'error',
        title: `That photo is too big. Choose one under ${formatFileSize(maxBytes)}.`,
      });
    } else {
      upload.mutate({ data: file });
    }
  };

  return (
    <div className="flex flex-wrap gap-2">
      <input
        ref={input}
        type="file"
        accept={PHOTO_TYPES.join(',')}
        hidden
        aria-label="Profile photo"
        onChange={(event) => {
          choose(event.target.files?.[0]);
          // Choosing the same file again should still upload it.
          event.target.value = '';
        }}
      />
      <Button
        variant="secondary"
        size="sm"
        icon={<Camera aria-hidden className="size-4" />}
        loading={upload.isPending}
        onClick={() => input.current?.click()}
      >
        Change photo
      </Button>
      {hasPhoto && (
        <Button
          variant="ghost"
          size="sm"
          loading={remove.isPending}
          onClick={() => remove.mutate(undefined)}
        >
          Remove
        </Button>
      )}
    </div>
  );
}
