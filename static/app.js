// Global variables
let uploadedFiles = [];
let extractedTexts = [];
let translationResults = [];
let currentLanguages = { source: 'auto', target: 'en' };

// DOM elements
const elements = {
    uploadArea: document.getElementById('upload-area'),
    fileInput: document.getElementById('file-input'),
    fileList: document.getElementById('file-list'),
    extractBtn: document.getElementById('extract-btn'),
    translateBtn: document.getElementById('translate-btn'),
    startTranslationBtn: document.getElementById('start-translation-btn'),
    extractedText: document.getElementById('extracted-text'),
    extractionStats: document.getElementById('extraction-stats'),
    sourceLanguage: document.getElementById('source-language'),
    targetLanguage: document.getElementById('target-language'),
    swapLanguages: document.getElementById('swap-languages'),
    originalTextDisplay: document.getElementById('original-text-display'),
    translatedTextDisplay: document.getElementById('translated-text-display'),
    translationInfo: document.getElementById('translation-info'),
    loadingOverlay: document.getElementById('loading-overlay'),
    loadingText: document.getElementById('loading-text'),
    progressContainer: document.getElementById('progress-container'),
    progressFill: document.getElementById('progress-fill'),
    progressText: document.getElementById('progress-text'),
    errorContainer: document.getElementById('error-container'),
    errorText: document.getElementById('error-text'),
    closeError: document.getElementById('close-error')
};

// Initialize the application
document.addEventListener('DOMContentLoaded', function() {
    initializeEventListeners();
});

// Event listeners setup
function initializeEventListeners() {
    // File upload events
    elements.uploadArea.addEventListener('click', () => elements.fileInput.click());
    elements.uploadArea.addEventListener('dragover', handleDragOver);
    elements.uploadArea.addEventListener('dragleave', handleDragLeave);
    elements.uploadArea.addEventListener('drop', handleFileDrop);
    elements.fileInput.addEventListener('change', handleFileSelect);
    
    // Button events
    elements.extractBtn.addEventListener('click', extractText);
    elements.translateBtn.addEventListener('click', showTranslationSection);
    elements.startTranslationBtn.addEventListener('click', startTranslation);
    elements.swapLanguages.addEventListener('click', swapLanguages);
    
    // Tab events
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', (e) => switchTab(e.target.dataset.tab));
    });
    
    // Export format events
    document.querySelectorAll('.format-btn').forEach(btn => {
        btn.addEventListener('click', (e) => exportFile(e.currentTarget.dataset.format));
    });
    
    // Language change events
    elements.sourceLanguage.addEventListener('change', updateSourceLanguage);
    elements.targetLanguage.addEventListener('change', updateTargetLanguage);
    
    // Error handling
    elements.closeError.addEventListener('click', hideError);
    
    // Text-to-Speech button
    document.getElementById('play-tts-btn').addEventListener('click', function() {
        // Get the text you want to convert (example: from extracted or translated text)
        const text = document.getElementById('extracted-text').innerText || document.getElementById('translated-text-display').innerText;
        const language = 'en'; // Or get from user selection
        fetch('/tts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text, language })
        })
        .then(response => response.json())
        .then(data => {
            if (data.audio_url) {
                const audio = document.getElementById('tts-audio');
                audio.src = data.audio_url + '?t=' + new Date().getTime(); // Prevent caching
                audio.style.display = 'block';
                audio.play();
            }
        });
    });
    
    document.getElementById('play-tts-translated-btn').addEventListener('click', function() {
        const text = document.getElementById('translated-text-display').innerText;
        const language = document.getElementById('target-language').value || 'en';
        fetch('/tts_translated', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text, language })
        })
        .then(response => response.json())
        .then(data => {
            if (data.audio_url) {
                const audio = document.getElementById('tts-translated-audio');
                audio.src = data.audio_url + '?t=' + new Date().getTime();
                audio.style.display = 'block';
                audio.play();
            }
        });
    });
    
    document.getElementById('ner-btn').addEventListener('click', function() {
        const text = document.getElementById('extracted-text').innerText || document.getElementById('translated-text-display').innerText;
        fetch('/ner', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text })
        })
        .then(response => response.json())
        .then(data => {
            const container = document.getElementById('ner-results');
            if (data.entities && data.entities.length > 0) {
                let html = '<h4>Named Entities:</h4><ul>';
                data.entities.forEach(ent => {
                    html += `<li><strong>${ent.text}</strong> <span style="color:#6366f1;">(${ent.label})</span></li>`;
                });
                html += '</ul>';
                container.innerHTML = html;
            } else {
                container.innerHTML = '<p>No entities found.</p>';
            }
        });
    });
}

// File handling functions
function handleDragOver(e) {
    e.preventDefault();
    elements.uploadArea.classList.add('drag-over');
}

function handleDragLeave(e) {
    e.preventDefault();
    elements.uploadArea.classList.remove('drag-over');
}

function handleFileDrop(e) {
    e.preventDefault();
    elements.uploadArea.classList.remove('drag-over');
    const files = Array.from(e.dataTransfer.files);
    addFiles(files);
}

function handleFileSelect(e) {
    const files = Array.from(e.target.files);
    addFiles(files);
}

function addFiles(files) {
    const validFiles = files.filter(file => {
        const allowedTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/tiff', 'image/bmp', 'image/gif', 'application/pdf'];
        return allowedTypes.includes(file.type) && file.size <= 50 * 1024 * 1024; // 50MB limit
    });

    if (validFiles.length !== files.length) {
        showError('Some files were skipped. Only JPG, PNG, PDF, TIFF, BMP, GIF files under 50MB are allowed.');
    }

    validFiles.forEach(file => {
        if (!uploadedFiles.find(f => f.name === file.name && f.size === file.size)) {
            uploadedFiles.push(file);
        }
    });

    updateFileList();
    updateExtractButton();
}

function updateFileList() {
    elements.fileList.innerHTML = '';
    
    uploadedFiles.forEach((file, index) => {
        const fileItem = document.createElement('div');
        fileItem.className = 'file-item';
        
        const fileIcon = getFileIcon(file.type);
        const fileSize = formatFileSize(file.size);
        
        fileItem.innerHTML = `
            <div class="file-info">
                <i class="fas ${fileIcon} file-icon"></i>
                <div class="file-details">
                    <h4>${file.name}</h4>
                    <p>${fileSize} • ${file.type.split('/')[1].toUpperCase()}</p>
                </div>
            </div>
            <button class="remove-file" onclick="removeFile(${index})">
                <i class="fas fa-times"></i>
            </button>
        `;
        
        elements.fileList.appendChild(fileItem);
    });
}

function removeFile(index) {
    uploadedFiles.splice(index, 1);
    updateFileList();
    updateExtractButton();
}

function getFileIcon(mimeType) {
    if (mimeType.startsWith('image/')) return 'fa-image';
    if (mimeType === 'application/pdf') return 'fa-file-pdf';
    return 'fa-file';
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function updateExtractButton() {
    elements.extractBtn.disabled = uploadedFiles.length === 0;
}

// OCR Text Extraction
async function extractText() {
    if (uploadedFiles.length === 0) return;
    
    showLoading('Extracting text from documents...');
    showProgress();
    
    try {
        const formData = new FormData();
        uploadedFiles.forEach(file => {
            formData.append('files', file);
        });
        
        const response = await fetch('/api/extract-text', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const result = await response.json();
        
        if (result.success) {
            extractedTexts = result.extracted_texts;
            displayExtractionResults(result);
            showSection('extraction-section');
        } else {
            throw new Error(result.error || 'Text extraction failed');
        }
    } catch (error) {
        console.error('Extraction error:', error);
        showError('Failed to extract text: ' + error.message);
    } finally {
        hideLoading();
        hideProgress();
    }
}

function displayExtractionResults(result) {
    // Display combined text
    const combinedText = result.extracted_texts.join('\n\n--- PAGE BREAK ---\n\n');
    elements.extractedText.textContent = combinedText || 'No text found in the uploaded documents.';
    
    // Display statistics
    const stats = {
        'Total Pages': result.extracted_texts.length,
        'Total Characters': combinedText.length,
        'Total Words': combinedText.split(/\s+/).filter(word => word.length > 0).length,
        'Processing Time': result.processing_time ? `${result.processing_time.toFixed(2)}s` : 'N/A'
    };
    
    elements.extractionStats.innerHTML = Object.entries(stats)
        .map(([label, value]) => `
            <div class="stat-item">
                <span class="stat-label">${label}:</span>
                <span class="stat-value">${value}</span>
            </div>
        `).join('');
}

// Translation functions
function showTranslationSection() {
    showSection('translation-section');
}

function updateSourceLanguage() {
    currentLanguages.source = elements.sourceLanguage.value;
}

function updateTargetLanguage() {
    currentLanguages.target = elements.targetLanguage.value;
}

function swapLanguages() {
    if (currentLanguages.source === 'auto') {
        showError('Cannot swap when source language is set to auto-detect');
        return;
    }
    
    const temp = currentLanguages.source;
    currentLanguages.source = currentLanguages.target;
    currentLanguages.target = temp;
    
    elements.sourceLanguage.value = currentLanguages.source;
    elements.targetLanguage.value = currentLanguages.target;
}

async function startTranslation() {
    if (extractedTexts.length === 0) {
        showError('No text available for translation');
        return;
    }
    
    showLoading('Translating text...');
    showProgress();
    
    try {
        const response = await fetch('/api/translate-text', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                texts: extractedTexts,
                source_language: currentLanguages.source,
                target_language: currentLanguages.target
            })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const result = await response.json();
        
        if (result.success) {
            translationResults = result.translations;
            displayTranslationResults(result);
            showSection('results-section');
            showSection('export-section');
        } else {
            throw new Error(result.error || 'Translation failed');
        }
    } catch (error) {
        console.error('Translation error:', error);
        showError('Failed to translate text: ' + error.message);
    } finally {
        hideLoading();
        hideProgress();
    }
}

function displayTranslationResults(result) {
    // Display original text
    const originalText = extractedTexts.join('\n\n--- PAGE BREAK ---\n\n');
    elements.originalTextDisplay.textContent = originalText;
    
    // Display translated text
    const translatedText = result.translations.map(t => t.translated_text).join('\n\n--- PAGE BREAK ---\n\n');
    elements.translatedTextDisplay.textContent = translatedText;
    
    // Display translation info
    const avgConfidence = result.translations.reduce((sum, t) => sum + t.confidence, 0) / result.translations.length;
    const totalProcessingTime = result.translations.reduce((sum, t) => sum + t.processing_time, 0);
    
    elements.translationInfo.innerHTML = `
        <div class="info-grid">
            <div class="info-item">
                <div class="info-label">Source Language</div>
                <div class="info-value">${getLanguageName(result.translations[0]?.source_language || 'unknown')}</div>
            </div>
            <div class="info-item">
                <div class="info-label">Target Language</div>
                <div class="info-value">${getLanguageName(currentLanguages.target)}</div>
            </div>
            <div class="info-item">
                <div class="info-label">Confidence</div>
                <div class="info-value">${(avgConfidence * 100).toFixed(1)}%</div>
            </div>
            <div class="info-item">
                <div class="info-label">Processing Time</div>
                <div class="info-value">${totalProcessingTime.toFixed(2)}s</div>
            </div>
        </div>
    `;
}

function getLanguageName(code) {
    const languages = {
        'auto': 'Auto-detect',
        'en': 'English',
        'es': 'Spanish',
        'fr': 'French',
        'de': 'German',
        'it': 'Italian',
        'pt': 'Portuguese',
        'ru': 'Russian',
        'zh': 'Chinese',
        'ja': 'Japanese',
        'ko': 'Korean',
        'ar': 'Arabic',
        'hi': 'Hindi',
        'ta': 'Tamil'
    };
    return languages[code] || code.toUpperCase();
}

// Tab switching
function switchTab(tabName) {
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    document.querySelectorAll('.tab-pane').forEach(pane => pane.classList.remove('active'));
    
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
    document.getElementById(`${tabName}-tab`).classList.add('active');
}

// Export functions
async function exportFile(format) {
    if (!translationResults.length && !extractedTexts.length) {
        showError('No data available for export');
        return;
    }
    
    showLoading(`Generating ${format.toUpperCase()} file...`);
    
    try {
        const includeOriginal = document.getElementById('include-original').checked;
        const includeMetadata = document.getElementById('include-metadata').checked;
        
        const exportData = {
            format: format,
            original_texts: includeOriginal ? extractedTexts : [],
            translated_texts: translationResults.map(t => t.translated_text),
            include_metadata: includeMetadata,
            source_language: translationResults[0]?.source_language || 'unknown',
            target_language: currentLanguages.target,
            translation_summary: {
                total_pages: translationResults.length,
                avg_confidence: translationResults.reduce((sum, t) => sum + t.confidence, 0) / translationResults.length,
                processing_time: translationResults.reduce((sum, t) => sum + t.processing_time, 0)
            }
        };
        
        const response = await fetch('/api/export-file', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(exportData)
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        // Get the filename from response headers
        const contentDisposition = response.headers.get('content-disposition');
        const filename = contentDisposition 
            ? contentDisposition.split('filename=')[1].replace(/"/g, '')
            : `translation_result.${format}`;
        
        // Download the file
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
        
        showSuccess(`${format.toUpperCase()} file downloaded successfully!`);
    } catch (error) {
        console.error('Export error:', error);
        showError('Failed to export file: ' + error.message);
    } finally {
        hideLoading();
    }
}

// UI Helper functions
function showSection(sectionId) {
    document.getElementById(sectionId).classList.remove('hidden');
}

function hideSection(sectionId) {
    document.getElementById(sectionId).classList.add('hidden');
}

function showLoading(message = 'Processing...') {
    elements.loadingText.textContent = message;
    elements.loadingOverlay.classList.remove('hidden');
}

function hideLoading() {
    elements.loadingOverlay.classList.add('hidden');
}

function showProgress() {
    elements.progressContainer.classList.remove('hidden');
    updateProgress(0);
}

function hideProgress() {
    elements.progressContainer.classList.add('hidden');
}

function updateProgress(percentage) {
    elements.progressFill.style.width = `${percentage}%`;
    elements.progressText.textContent = `${percentage}%`;
}

function showError(message) {
    elements.errorText.textContent = message;
    elements.errorContainer.classList.remove('hidden');
    
    // Auto-hide after 5 seconds
    setTimeout(() => {
        hideError();
    }, 5000);
}

function hideError() {
    elements.errorContainer.classList.add('hidden');
}

function showSuccess(message) {
    // Create a success notification similar to error
    const successContainer = document.createElement('div');
    successContainer.className = 'error-container'; // Reuse styling
    successContainer.style.position = 'fixed';
    successContainer.style.top = '20px';
    successContainer.style.right = '20px';
    successContainer.style.zIndex = '1001';
    
    successContainer.innerHTML = `
        <div class="error-message" style="background: #27ae60;">
            <i class="fas fa-check-circle"></i>
            <span>${message}</span>
            <button class="close-error" onclick="this.parentElement.parentElement.remove()">×</button>
        </div>
    `;
    
    document.body.appendChild(successContainer);
    
    // Auto-remove after 3 seconds
    setTimeout(() => {
        if (successContainer.parentElement) {
            successContainer.remove();
        }
    }, 3000);
}