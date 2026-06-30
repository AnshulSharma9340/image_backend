/**
 * Nexus Forge — Campaign Studio Core State & Interface Manager
 * Production-ready with bulletproof error handling.
 */
class CampaignStudioManager {
    constructor() {
        this.state = {
            activeTab: 'preview',
            productImageFile: null,
            productImageDataUrl: null,
            brandLogoFile: null,
            brandLogoDataUrl: null,
            aspectRatio: '1:1',
            brandContext: {
                theme_color: '#6366F1',
                campaign_type: '',
                tagline: '',
                brand_description: '',
                campaign_description: ''
            },
            targetVariations: 4,
            isProcessing: false,
            generatedPrompt: null,
            generationError: null,
        };

        this.apiBaseUrl = 'http://localhost:8000';

        this.initDOMElements();
        this.registerEventBindings();
        this.updatePayloadInspector();
        this._syncSubmitButton(); // Disable submit until image is loaded
    }

    // Enable/disable the submit button based on whether image is ready
    _syncSubmitButton() {
        const ready = !!(this.state.productImageFile && this.state.productImageDataUrl);
        if (!this.state.isProcessing) {
            this.dom.btnSubmit.disabled = !ready;
            this.dom.btnSubmit.title = ready ? '' : 'Upload a product image first';
        }
    }

    initDOMElements() {
        this.dom = {
            form: document.getElementById('campaignEngineForm'),
            productInput: document.getElementById('productImage'),
            dropzoneProduct: document.getElementById('dropzoneProduct'),
            emptyProductState: document.querySelector('#dropzoneProduct .state-empty'),
            loadedProductState: document.querySelector('#dropzoneProduct .state-loaded'),
            productFileName: document.getElementById('productFileNameDisplay'),
            productFileSize: document.getElementById('productFileSizeDisplay'),
            btnRemoveProduct: document.getElementById('btnRemoveProduct'),
            logoInput: document.getElementById('brandLogo'),
            dropzoneLogo: document.getElementById('dropzoneLogo'),
            emptyLogoState: document.querySelector('#dropzoneLogo .state-empty'),
            loadedLogoState: document.querySelector('#dropzoneLogo .state-loaded'),
            logoFileName: document.getElementById('logoFileNameDisplay'),
            logoFileSize: document.getElementById('logoFileSizeDisplay'),
            btnRemoveLogo: document.getElementById('btnRemoveLogo'),
            campaignType: document.getElementById('campaignType'),
            themeColor: document.getElementById('themeColor'),
            themeColorHex: document.getElementById('themeColorHex'),
            tagline: document.getElementById('tagline'),
            brandDescription: document.getElementById('brandDescription'),
            campaignDescription: document.getElementById('campaignDescription'),
            targetVariations: document.getElementById('targetVariations'),
            aspectRatio: document.getElementById('aspectRatio'),
            btnSubmit: document.getElementById('btnSubmitEngine'),
            btnSubmitText: document.querySelector('#btnSubmitEngine .btn-text'),
            btnSubmitSpinner: document.querySelector('#btnSubmitEngine .spinner'),
            tabButtons: document.querySelectorAll('.tab-btn'),
            tabPanels: document.querySelectorAll('.tab-panel'),
            canvasEmptyState: document.getElementById('canvasEmptyState'),
            compositionViewport: document.getElementById('compositionViewport'),
            productCanvasPreview: document.getElementById('productCanvasPreview'),
            payloadDebug: document.getElementById('payloadDebugContainer'),
            btnCopyPayload: document.getElementById('btnCopyPayload'),
            promptOutputContainer: document.getElementById('promptOutputContainer'),
            positivePromptDisplay: document.getElementById('positivePromptDisplay'),
            negativePromptDisplay: document.getElementById('negativePromptDisplay'),
            generationStatus: document.getElementById('generationStatus'),
            productImagePreview: document.getElementById('productImagePreview'),
            productCategoryDisplay: document.getElementById('productCategoryDisplay'),
            productShapeDisplay: document.getElementById('productShapeDisplay'),
            productColorsDisplay: document.getElementById('productColorsDisplay'),
            conditioningPayloadDisplay: document.getElementById('conditioningPayloadDisplay'),
        };
    }

    registerEventBindings() {
        this.dom.tabButtons.forEach(btn => btn.addEventListener('click', () => this.switchTab(btn.dataset.tab)));

        this.setupDropzone(this.dom.dropzoneProduct, this.dom.productInput, this.dom.emptyProductState, this.dom.loadedProductState,
            (file) => this.processProductFile(file));
        // 'Replace asset' — programmatic click on input (works even with pointer-events:none)
        this.dom.btnRemoveProduct.addEventListener('click', (e) => {
            e.stopPropagation();
            e.preventDefault();
            this.dom.productInput.click();
        });

        this.setupDropzone(this.dom.dropzoneLogo, this.dom.logoInput, this.dom.emptyLogoState, this.dom.loadedLogoState,
            (file) => this.processLogoFile(file));
        // 'Replace asset' — programmatic click on input
        this.dom.btnRemoveLogo.addEventListener('click', (e) => {
            e.stopPropagation();
            e.preventDefault();
            this.dom.logoInput.click();
        });

        this.dom.themeColor.addEventListener('input', (e) => {
            this.dom.themeColorHex.value = e.target.value.toUpperCase();
            this.synchronizeContextFields();
        });
        this.dom.themeColorHex.addEventListener('input', (e) => {
            const val = e.target.value;
            if (/^#[0-9A-F]{6}$/i.test(val)) {
                this.dom.themeColor.value = val;
                this.synchronizeContextFields();
            }
        });

        const contextInputs = [
            this.dom.campaignType, this.dom.tagline,
            this.dom.brandDescription, this.dom.campaignDescription,
            this.dom.targetVariations
        ];
        contextInputs.forEach(input => input.addEventListener('input', () => this.synchronizeContextFields()));
        // <select> elements fire 'change' not 'input' in some browsers
        this.dom.campaignType.addEventListener('change', () => this.synchronizeContextFields());

        this.dom.aspectRatio.addEventListener('change', (e) => {
            this.state.aspectRatio = e.target.value;
            this.dom.compositionViewport.setAttribute('data-ratio', this.state.aspectRatio);
            this.updatePayloadInspector();
        });

        this.dom.form.addEventListener('submit', (e) => { e.preventDefault(); return false; }); // safety net
        this.dom.btnSubmit.addEventListener('click', () => this.dispatchPipelineExecution());
        this.dom.btnCopyPayload.addEventListener('click', () => this.copyPayloadToClipboard());
    }

    setupDropzone(dropzoneElement, fileInput, emptyState, loadedState, onFileProcess) {
        ['dragenter', 'dragover'].forEach(eventName => {
            dropzoneElement.addEventListener(eventName, (e) => {
                e.preventDefault();
                dropzoneElement.classList.add('drag-over');
            }, false);
        });
        ['dragleave', 'drop'].forEach(eventName => {
            dropzoneElement.addEventListener(eventName, (e) => {
                e.preventDefault();
                dropzoneElement.classList.remove('drag-over');
            }, false);
        });
        dropzoneElement.addEventListener('drop', (e) => {
            const files = e.dataTransfer.files;
            if (files.length) onFileProcess(files[0]);
        });
        fileInput.addEventListener('change', (e) => {
            if (e.target.files.length) onFileProcess(e.target.files[0]);
            // Reset value so the same file can be re-selected next time
            e.target.value = '';
        });
    }

    processProductFile(file) {
        if (!['image/jpeg', 'image/png'].includes(file.type)) {
            alert('Invalid product image: must be JPEG or PNG.');
            return;
        }
        this.state.productImageFile = file;
        this.state.productImageDataUrl = null; // Will be set when FileReader finishes
        this.dom.productFileName.textContent = file.name;
        this.dom.productFileSize.textContent = `${(file.size / (1024 * 1024)).toFixed(2)} MB`;
        this.dom.emptyProductState.style.display = 'none';
        this.dom.loadedProductState.style.display = 'flex';
        // Disable the invisible file input so it can't intercept clicks meant for other dropzones
        this.dom.productInput.style.pointerEvents = 'none';
        this._syncSubmitButton(); // Still disabled — waiting for FileReader

        const reader = new FileReader();
        reader.onload = (e) => {
            this.state.productImageDataUrl = e.target.result;
            this.dom.productCanvasPreview.src = e.target.result;
            this.dom.canvasEmptyState.style.display = 'none';
            this.dom.compositionViewport.style.display = 'block';
            this.dom.compositionViewport.setAttribute('data-ratio', this.state.aspectRatio);
            this.updatePayloadInspector();
            this._syncSubmitButton(); // Enable now that image is ready
        };
        reader.onerror = () => {
            alert('Failed to read image file. Please try again.');
            this.resetProductFile();
        };
        reader.readAsDataURL(file);
    }

    resetProductFile() {
        this.state.productImageFile = null;
        this.state.productImageDataUrl = null;
        this.dom.productInput.value = '';
        this.dom.productInput.style.pointerEvents = ''; // Re-enable input so dropzone is clickable again
        this.dom.productCanvasPreview.src = '';
        this.dom.emptyProductState.style.display = '';
        this.dom.loadedProductState.style.display = 'none';
        this.dom.canvasEmptyState.style.display = '';
        this.dom.compositionViewport.style.display = 'none';
        this.updatePayloadInspector();
        this._syncSubmitButton(); // Disable button — no image anymore
    }

    processLogoFile(file) {
        if (!['image/jpeg', 'image/png', 'image/svg+xml'].includes(file.type)) {
            alert('Invalid logo file: must be JPEG, PNG, or SVG.');
            return;
        }
        this.state.brandLogoFile = file;
        this.dom.logoFileName.textContent = file.name;
        this.dom.logoFileSize.textContent = `${(file.size / (1024 * 1024)).toFixed(2)} MB`;
        this.dom.emptyLogoState.style.display = 'none';
        this.dom.loadedLogoState.style.display = 'flex';
        // Disable the invisible file input so it can't intercept clicks meant for other dropzones
        this.dom.logoInput.style.pointerEvents = 'none';

        const reader = new FileReader();
        reader.onload = (e) => {
            this.state.brandLogoDataUrl = e.target.result;
            this.updatePayloadInspector();
        };
        reader.readAsDataURL(file);
    }

    resetLogoFile() {
        this.state.brandLogoFile = null;
        this.state.brandLogoDataUrl = null;
        this.dom.logoInput.value = '';
        this.dom.logoInput.style.pointerEvents = ''; // Re-enable input so dropzone is clickable again
        this.dom.emptyLogoState.style.display = '';
        this.dom.loadedLogoState.style.display = 'none';
        this.updatePayloadInspector();
    }

    synchronizeContextFields() {
        this.state.brandContext = {
            theme_color: this.dom.themeColorHex.value.toUpperCase(),
            tagline: this.dom.tagline.value,
            brand_description: this.dom.brandDescription.value,
            campaign_description: this.dom.campaignDescription.value,
            campaign_type: this.dom.campaignType.value
        };
        this.state.targetVariations = parseInt(this.dom.targetVariations.value, 10) || 4;
        this.updatePayloadInspector();
    }

    generatePydanticSchemaObject() {
        const createFileMeta = (file, dataUrl) => {
    if (!file) return null;
    return {
        filename: file.name,
        content_type: file.type,
        byte_size: file.size,
        base64_stream_preview: dataUrl   // ← send the FULL data URI
    };
};

        return {
            product_image_meta: createFileMeta(this.state.productImageFile, this.state.productImageDataUrl),
            brand_logo_meta: createFileMeta(this.state.brandLogoFile, this.state.brandLogoDataUrl),
            brand_context: {
                theme_color: this.state.brandContext.theme_color || "#6366F1",
                tagline: this.state.brandContext.tagline || "",
                brand_description: this.state.brandContext.brand_description || "",
                campaign_description: this.state.brandContext.campaign_description || "",
                campaign_type: this.state.brandContext.campaign_type || ""
            },
            engine_configuration: {
                target_variations: this.state.targetVariations,
                spatial_aspect_ratio: this.state.aspectRatio,
                layout_aware_v2_zones: {
                    headline_zone: "top_left_55x25",
                    cta_zone: "bottom_right_35x12"
                }
            }
        };
    }

    updatePayloadInspector() {
        const payload = this.generatePydanticSchemaObject();
        // Deep clone and truncate base64 blobs for display — avoids freezing the browser with large images
        const display = JSON.parse(JSON.stringify(payload));
        if (display.product_image_meta?.base64_stream_preview) {
            display.product_image_meta.base64_stream_preview = '[IMAGE_DATA — truncated for display]';
        }
        if (display.brand_logo_meta?.base64_stream_preview) {
            display.brand_logo_meta.base64_stream_preview = '[IMAGE_DATA — truncated for display]';
        }
        this.dom.payloadDebug.textContent = JSON.stringify(display, null, 4);
    }

    switchTab(tabId) {
        this.state.activeTab = tabId;
        this.dom.tabButtons.forEach(btn => btn.classList.toggle('active', btn.dataset.tab === tabId));
        this.dom.tabPanels.forEach(panel => panel.classList.toggle('active', panel.id === `tab-${tabId}`));
    }

    async copyPayloadToClipboard() {
        const payload = this.generatePydanticSchemaObject();
        try {
            await navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
            const prevText = this.dom.btnCopyPayload.textContent;
            this.dom.btnCopyPayload.textContent = '✓ Copied!';
            this.dom.btnCopyPayload.style.color = '#10b981';
            setTimeout(() => {
                this.dom.btnCopyPayload.textContent = prevText;
                this.dom.btnCopyPayload.style.color = '';
            }, 2000);
        } catch (err) {
            console.error('Clipboard write failed.', err);
        }
    }

    setProcessingState(processing) {
        this.state.isProcessing = processing;
        if (processing) {
            this.dom.btnSubmit.disabled = true;
            this.dom.btnSubmitText.textContent = 'Running Model Inference…';
            this.dom.btnSubmitSpinner.removeAttribute('hidden');
        } else {
            this.dom.btnSubmitText.textContent = 'Execute Generation Pipeline';
            this.dom.btnSubmitSpinner.setAttribute('hidden', 'true');
            this._syncSubmitButton(); // Restore correct enabled/disabled state
        }
    }

    // ─── API Integration (with error capture) ──────────────────

    async dispatchPipelineExecution() {
        // Guard: must have image fully loaded
        if (!this.state.productImageFile || !this.state.productImageDataUrl) {
            return; // Button should already be disabled — this is a safety net
        }

        this.synchronizeContextFields();
        this.setProcessingState(true);
        this.clearGenerationOutput();

        const payload = this.generatePydanticSchemaObject();

        try {
            const endpoint = `${this.apiBaseUrl.replace(/\/+$|$/, '')}/api/campaigns/generate-prompt/`;
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `Server returned ${response.status}`);
            }

            const data = await response.json();
            this.state.generationError = null;

            // Attempt to display, but ALWAYS switch tab afterward
            try {
                this.displayGeneratedPrompts(data);
            } catch (displayErr) {
                console.error('Error displaying prompts:', displayErr);
                alert('Display error: ' + displayErr.message);
            }

            // Force tab switch regardless of display success
            this.switchTab('prompt');

        } catch (error) {
            console.error('Generation failed:', error);
            this.state.generationError = error.message;
            this.displayGenerationError(error.message);
            this.switchTab('prompt');  // Switch to prompt tab so user can see the error
        } finally {
            this.setProcessingState(false);
        }
    }

    displayGeneratedPrompts(data) {
        // Reset any previous error color
        if (this.dom.positivePromptDisplay) {
            this.dom.positivePromptDisplay.style.color = '';
        }

        // Positive & negative prompts
        if (this.dom.positivePromptDisplay) this.dom.positivePromptDisplay.textContent = data.positive_prompt || '—';
        if (this.dom.negativePromptDisplay) this.dom.negativePromptDisplay.textContent = data.negative_prompt || '—';

        // Product features (safe access with optional chaining)
        if (this.dom.productCategoryDisplay) {
            this.dom.productCategoryDisplay.textContent = data.product_features?.category || '—';
            this.dom.productShapeDisplay.textContent = data.product_features?.shape || '—';
            this.dom.productColorsDisplay.textContent = data.product_features?.dominant_colors?.join(', ') || '—';
        }

        // Product image
        if (this.dom.productImagePreview) {
            if (data.product_image_url) {
                this.dom.productImagePreview.src = `http://localhost:8000${data.product_image_url}`;
                this.dom.productImagePreview.style.display = 'block';
            } else {
                this.dom.productImagePreview.style.display = 'none';
            }
        }

        // Conditioning payload
        if (this.dom.conditioningPayloadDisplay) {
            this.dom.conditioningPayloadDisplay.textContent = data.conditioning_payload
                ? JSON.stringify(data.conditioning_payload, null, 2)
                : '—';
        }

        // Status
        if (this.dom.generationStatus) {
            this.dom.generationStatus.textContent = '✓ Pipeline data generated';
            this.dom.generationStatus.style.color = '#10b981';
        }
    }

    displayGenerationError(message) {
        // Show the error prominently in the positive prompt area (most visible)
        if (this.dom.positivePromptDisplay) {
            this.dom.positivePromptDisplay.textContent = `❌ Generation failed:\n\n${message}`;
            this.dom.positivePromptDisplay.style.color = '#ef4444';
        }
        if (this.dom.negativePromptDisplay) this.dom.negativePromptDisplay.textContent = '—';
        if (this.dom.productImagePreview) this.dom.productImagePreview.style.display = 'none';
        if (this.dom.productCategoryDisplay) this.dom.productCategoryDisplay.textContent = '—';
        if (this.dom.productShapeDisplay) this.dom.productShapeDisplay.textContent = '—';
        if (this.dom.productColorsDisplay) this.dom.productColorsDisplay.textContent = '—';
        if (this.dom.conditioningPayloadDisplay) this.dom.conditioningPayloadDisplay.textContent = '—';
        if (this.dom.generationStatus) {
            this.dom.generationStatus.textContent = `✗ Error`;
            this.dom.generationStatus.style.color = '#ef4444';
        }
    }

    clearGenerationOutput() {
        if (this.dom.positivePromptDisplay) this.dom.positivePromptDisplay.textContent = 'Generating...';
        if (this.dom.negativePromptDisplay) this.dom.negativePromptDisplay.textContent = 'Generating...';
        if (this.dom.productImagePreview) this.dom.productImagePreview.style.display = 'none';
        if (this.dom.productCategoryDisplay) this.dom.productCategoryDisplay.textContent = '—';
        if (this.dom.productShapeDisplay) this.dom.productShapeDisplay.textContent = '—';
        if (this.dom.productColorsDisplay) this.dom.productColorsDisplay.textContent = '—';
        if (this.dom.conditioningPayloadDisplay) this.dom.conditioningPayloadDisplay.textContent = 'Generating...';
        if (this.dom.generationStatus) {
            this.dom.generationStatus.textContent = 'Processing...';
            this.dom.generationStatus.style.color = '#6366f1';
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.CampaignStudio = new CampaignStudioManager();
});