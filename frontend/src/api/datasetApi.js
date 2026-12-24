import apiClient from './client';
import { uploadPresigned } from '@vercel/blob/client';

const MAX_UPLOAD_SIZE_BYTES = 50 * 1024 * 1024;

function getUploadServiceUrl() {
  const uploadServiceUrl = import.meta.env.VITE_BLOB_UPLOAD_SERVICE_URL;
  if (!uploadServiceUrl) {
    throw new Error('The production Blob upload service is not configured.');
  }
  return uploadServiceUrl;
}

async function getUploadReservation(file, signal) {
  const response = await fetch(getUploadServiceUrl(), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      type: 'modelmind.create-upload',
      payload: { filename: file.name, size: file.size },
    }),
    signal,
  });

  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(result?.error || 'Unable to authorize the CSV upload.');
  }
  if (
    !result ||
    typeof result !== 'object' ||
    typeof result.dataset_id !== 'string' ||
    !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(
      result.dataset_id
    ) ||
    typeof result.pathname !== 'string' ||
    result.pathname !== `datasets/${result.dataset_id}.csv` ||
    typeof result.authorization !== 'string'
  ) {
    throw new Error('The upload service returned an invalid reservation.');
  }
  return result;
}

/**
 * Uploads a CSV to private Vercel Blob in production and uses the local
 * multipart endpoint during development.
 *
 * @param {File} file - The CSV file to upload.
 * @param {Function} onUploadProgress - Callback for tracking upload progress.
 * @param {AbortSignal} signal - Optional abort signal for cancellation.
 * @returns {Promise<Object>} Backend response with dataset metadata and dataset_id.
 */
export async function uploadDataset(file, onUploadProgress, signal) {
  try {
    if (import.meta.env.PROD) {
      if (!file || file.size > MAX_UPLOAD_SIZE_BYTES) {
        throw new Error('File size exceeds the maximum allowed limit of 50 MB.');
      }

      const uploadServiceUrl = getUploadServiceUrl();
      const reservation = await getUploadReservation(file, signal);
      const uploadedBlob = await uploadPresigned(
        reservation.pathname,
        file,
        {
          access: 'private',
          handleUploadUrl: uploadServiceUrl,
          clientPayload: reservation.authorization,
          contentType: 'text/csv',
          abortSignal: signal,
          onUploadProgress: ({ percentage }) => {
            if (onUploadProgress) onUploadProgress(Math.round(percentage));
          },
        }
      );

      if (uploadedBlob.pathname !== reservation.pathname) {
        throw new Error('The uploaded Blob pathname did not match its reservation.');
      }

      const response = await apiClient.post(
        '/upload/finalize',
        {
          dataset_id: reservation.dataset_id,
          pathname: reservation.pathname,
          filename: file.name,
        },
        { signal }
      );
      if (onUploadProgress) onUploadProgress(100);
      return response.data;
    }

    const formData = new FormData();
    formData.append('file', file);

    const response = await apiClient.post('/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (progressEvent) => {
        if (onUploadProgress && progressEvent.total) {
          const percentCompleted = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          onUploadProgress(percentCompleted);
        }
      },
      signal,
    });

    return response.data;
  } catch (error) {
    if (signal?.aborted) {
      const cancellationError = new Error('canceled');
      cancellationError.name = 'CanceledError';
      throw cancellationError;
    }
    throw error;
  }
}

/**
 * Generates or retrieves a comprehensive dataset profile via POST /profile.
 *
 * @param {string} datasetId - The UUID of the stored dataset.
 * @param {AbortSignal} signal - Optional abort signal for cancellation.
 * @returns {Promise<Object>} Backend response containing profile report data.
 */
export async function getDatasetProfile(datasetId, signal) {
  const response = await apiClient.post(
    `/profile?dataset_id=${encodeURIComponent(datasetId)}`,
    { dataset_id: datasetId },
    { signal }
  );
  return response.data;
}

/**
 * Performs data quality inspection via POST /quality.
 *
 * @param {string} datasetId - The UUID of the stored dataset.
 * @param {AbortSignal} signal - Optional abort signal for cancellation.
 * @returns {Promise<Object>} Backend response containing quality report data.
 */
export async function getDatasetQuality(datasetId, signal) {
  const response = await apiClient.post(
    `/quality?dataset_id=${encodeURIComponent(datasetId)}`,
    { dataset_id: datasetId },
    { signal }
  );
  return response.data;
}

/**
 * Analyzes dataset intelligence and machine learning suitability via POST /intelligence.
 *
 * @param {string} datasetId - The UUID of the stored dataset.
 * @param {AbortSignal} signal - Optional abort signal for cancellation.
 * @returns {Promise<Object>} Backend response containing intelligence report data.
 */
export async function getDatasetIntelligence(datasetId, signal) {
  const response = await apiClient.post(
    `/intelligence?dataset_id=${encodeURIComponent(datasetId)}`,
    { dataset_id: datasetId },
    { signal }
  );
  return response.data;
}

/**
 * Executes user-approved dataset cleaning operations via POST /clean.
 *
 * @param {string} datasetId - The UUID of the original dataset.
 * @param {Object} operations - Dictionary of cleaning operations.
 * @param {AbortSignal} signal - Optional abort signal for cancellation.
 * @returns {Promise<Object>} Backend response containing cleaned_dataset_id, download_url, and cleaning report.
 */
export async function cleanDataset(datasetId, operations = {}, signal) {
  const response = await apiClient.post(
    `/clean?dataset_id=${encodeURIComponent(datasetId)}`,
    {
      dataset_id: datasetId,
      operations: operations || {},
    },
    { signal }
  );
  return response.data;
}

/**
 * Fetches a bounded preview and total dimensions for a stored cleaned dataset.
 *
 * @param {string} datasetId - The UUID of the cleaned dataset.
 * @param {AbortSignal} signal - Optional abort signal for cancellation.
 * @returns {Promise<Object>} Preview rows, column names, and total dimensions.
 */
export async function getCleanedDatasetPreview(datasetId, signal) {
  const response = await apiClient.get(
    `/clean/preview/${encodeURIComponent(datasetId)}`,
    { signal }
  );
  return response.data;
}

/**
 * Downloads a cleaned dataset CSV file via GET /clean/download/{dataset_id}.
 *
 * @param {string} datasetId - The UUID of the cleaned dataset.
 * @param {string} filename - Desired filename for download.
 * @returns {Promise<void>}
 */
export async function downloadCleanedDataset(datasetId, filename = 'cleaned_dataset.csv') {
  const response = await apiClient.get(`/clean/download/${encodeURIComponent(datasetId)}`, {
    responseType: 'blob',
  });

  const blob = new Blob([response.data], { type: 'text/csv' });
  const downloadUrl = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = downloadUrl;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  link.parentNode.removeChild(link);
  setTimeout(() => window.URL.revokeObjectURL(downloadUrl), 1000);
}

