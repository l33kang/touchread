/**
 * Focus Engine for Stage 2 Interactive Reading
 *
 * Handles synchronized text highlighting with audio playback,
 * sentence navigation, and reading focus management.
 */

export interface Sentence {
  index: number;
  text: string;
  startTime: number;  // milliseconds
  endTime: number;    // milliseconds
  element?: HTMLElement;
}

export interface TimingMap {
  sentence_index: number;
  text: string;
  start_ms: number;
  end_ms: number;
  duration_ms: number;
  word_count: number;
}

export interface FocusEngineConfig {
  /** CSS selector for sentence elements */
  sentenceSelector: string;
  /** CSS class for currently focused sentence */
  focusClass: string;
  /** CSS class for already read sentences */
  readClass: string;
  /** CSS class for upcoming sentences */
  upcomingClass: string;
  /** Scroll behavior: 'auto' | 'smooth' | 'center' */
  scrollBehavior: 'auto' | 'smooth' | 'center';
  /** Scroll margin from top (pixels) */
  scrollMargin: number;
  /** Highlight padding (pixels) */
  highlightPadding: number;
  /** Enable keyboard navigation */
  keyboardNavigation: boolean;
  /** Auto-advance to next sentence on click */
  clickToFocus: boolean;
  /** Debounce time for time updates (ms) */
  updateDebounce: number;
}

export interface FocusEngineState {
  currentIndex: number;
  isPlaying: boolean;
  currentTime: number;
  sentences: Sentence[];
  totalDuration: number;
}

type FocusEngineCallbacks = {
  onSentenceChange?: (sentence: Sentence, index: number) => void;
  onPlaybackEnd?: () => void;
  onError?: (error: Error) => void;
};

/**
 * Main FocusEngine class for managing reading focus synchronization.
 */
export class FocusEngine {
  private config: FocusEngineConfig;
  private callbacks: FocusEngineCallbacks;
  private state: FocusEngineState;
  private lastUpdateTime: number = -Infinity;
  private audioElement: HTMLAudioElement | null = null;
  private sentenceElements: Map<number, HTMLElement> = new Map();
  private containerElement: HTMLElement | null = null;
  private boundHandleTimeUpdate: (event: Event) => void;
  private boundHandleAudioError: (event: Event) => void;
  private boundHandleKeyDown: (event: KeyboardEvent) => void;
  private boundHandleClick: (event: MouseEvent) => void;

  constructor(
    container: HTMLElement | string,
    timingMap: TimingMap[],
    audioElement: HTMLAudioElement,
    config?: Partial<FocusEngineConfig>,
    callbacks?: FocusEngineCallbacks
  ) {
    // Default configuration
    this.config = {
      sentenceSelector: '[data-sentence-index]',
      focusClass: 'sentence-focused',
      readClass: 'sentence-read',
      upcomingClass: 'sentence-upcoming',
      scrollBehavior: 'smooth',
      scrollMargin: 80,
      highlightPadding: 4,
      keyboardNavigation: true,
      clickToFocus: true,
      updateDebounce: 50,
      ...config,
    };

    this.callbacks = callbacks || {};

    // Initialize state
    this.state = {
      currentIndex: -1,
      isPlaying: false,
      currentTime: 0,
      sentences: timingMap.map((tm) => ({
        index: tm.sentence_index,
        text: tm.text,
        startTime: tm.start_ms,
        endTime: tm.end_ms,
      })),
      totalDuration: timingMap[timingMap.length - 1]?.end_ms || 0,
    };

    // Get container element
    this.containerElement =
      typeof container === 'string'
        ? document.querySelector(container)
        : container;

    if (!this.containerElement) {
      throw new Error('FocusEngine: Container element not found');
    }

    // Set up audio element
    this.audioElement = audioElement;

    // Bind event handlers
    this.boundHandleTimeUpdate = this.handleTimeUpdate.bind(this);
    this.boundHandleAudioError = this.handleAudioError.bind(this);
    this.boundHandleKeyDown = this.handleKeyDown.bind(this);
    this.boundHandleClick = this.handleClick.bind(this);

    // Initialize
    this.initialize();
  }

  /**
   * Initialize the focus engine - find sentence elements, set up listeners.
   */
  private initialize(): void {
    // Find all sentence elements
    const elements = this.containerElement!.querySelectorAll(
      this.config.sentenceSelector
    ) as NodeListOf<HTMLElement>;

    elements.forEach((el) => {
      const index = parseInt(el.dataset.sentenceIndex || '-1', 10);
      if (!isNaN(index)) {
        this.sentenceElements.set(index, el);
        // Add click handler if enabled
        if (this.config.clickToFocus) {
          el.addEventListener('click', this.boundHandleClick);
        }
      }
    });

    // Add keyboard listener if enabled
    if (this.config.keyboardNavigation) {
      document.addEventListener('keydown', this.boundHandleKeyDown);
    }

    // Add audio event listeners
    if (this.audioElement) {
      this.audioElement.addEventListener('timeupdate', this.boundHandleTimeUpdate);
      this.audioElement.addEventListener('ended', this.handleAudioEnded.bind(this));
      this.audioElement.addEventListener('play', this.handlePlay.bind(this));
      this.audioElement.addEventListener('pause', this.handlePause.bind(this));
      this.audioElement.addEventListener('error', this.boundHandleAudioError);
    }

    // Set initial classes
    this.updateSentenceClasses();
  }

  /**
   * Handle audio timeupdate event - debounced for performance.
   */
  private handleTimeUpdate(): void {
    const now = performance.now();

    // Debounce updates
    if (now - this.lastUpdateTime < this.config.updateDebounce) {
      return;
    }
    this.lastUpdateTime = now;

    if (!this.audioElement) return;

    const currentTime = this.audioElement.currentTime * 1000; // Convert to ms
    this.state.currentTime = currentTime;

    // Find current sentence
    const newIndex = this.findSentenceAtTime(currentTime);

    if (newIndex !== this.state.currentIndex) {
      this.state.currentIndex = newIndex;
      this.updateSentenceClasses();
      this.scrollToCurrentSentence();

      // Trigger callback
      if (newIndex >= 0 && this.callbacks.onSentenceChange) {
        const sentence = this.state.sentences[newIndex];
        if (sentence) {
          this.callbacks.onSentenceChange(sentence, newIndex);
        }
      }
    }
  }

  /**
   * Find the sentence index at a given time.
   */
  private findSentenceAtTime(time: number): number {
    for (let i = 0; i < this.state.sentences.length; i++) {
      const sentence = this.state.sentences[i];
      if (time >= sentence.startTime && time < sentence.endTime) {
        return i;
      }
    }
    // If past end, return last sentence
    if (time >= this.state.totalDuration) {
      return this.state.sentences.length - 1;
    }
    return -1;
  }

  /**
   * Update CSS classes on sentence elements based on current state.
   */
  private updateSentenceClasses(): void {
    this.sentenceElements.forEach((el, index) => {
      // Remove all classes first
      el.classList.remove(
        this.config.focusClass,
        this.config.readClass,
        this.config.upcomingClass
      );

      if (index < this.state.currentIndex) {
        el.classList.add(this.config.readClass);
      } else if (index === this.state.currentIndex) {
        el.classList.add(this.config.focusClass);
      } else {
        el.classList.add(this.config.upcomingClass);
      }
    });
  }

  /**
   * Scroll current sentence into view.
   */
  private scrollToCurrentSentence(): void {
    const currentEl = this.sentenceElements.get(this.state.currentIndex);
    if (!currentEl) return;

    const container = this.containerElement!;
    const containerRect = container.getBoundingClientRect();
    const elementRect = currentEl.getBoundingClientRect();

    // Check if element is already visible
    const isVisible =
      elementRect.top >= containerRect.top + this.config.scrollMargin &&
      elementRect.bottom <= containerRect.bottom - this.config.scrollMargin;

    if (!isVisible) {
      currentEl.scrollIntoView({
        behavior:
          this.config.scrollBehavior === 'center'
            ? 'auto'
            : this.config.scrollBehavior,
        block: 'center',
      });
    }
  }

  /**
   * Handle click on a sentence element.
   */
  private handleClick(event: MouseEvent): void {
    const target = event.target as HTMLElement;
    const sentenceEl = target.closest(this.config.sentenceSelector) as HTMLElement;

    if (!sentenceEl) return;

    const index = parseInt(sentenceEl.dataset.sentenceIndex || '-1', 10);
    if (isNaN(index)) return;

    this.seekToSentence(index);
  }

  /**
   * Handle keyboard navigation.
   */
  private handleKeyDown(event: KeyboardEvent): void {
    // Only handle if not in an input/textarea
    const target = event.target as HTMLElement;
    if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable) {
      return;
    }

    switch (event.key) {
      case 'ArrowRight':
      case 'ArrowDown':
        event.preventDefault();
        this.nextSentence();
        break;
      case 'ArrowLeft':
      case 'ArrowUp':
        event.preventDefault();
        this.previousSentence();
        break;
      case 'Home':
        event.preventDefault();
        this.firstSentence();
        break;
      case 'End':
        event.preventDefault();
        this.lastSentence();
        break;
      case ' ':
        // Space toggles play/pause
        if (!this.audioElement) return;
        event.preventDefault();
        this.togglePlayPause();
        break;
    }
  }

  /**
   * Handle audio play event.
   */
  private handlePlay(): void {
    this.state.isPlaying = true;
  }

  /**
   * Handle audio pause event.
   */
  private handlePause(): void {
    this.state.isPlaying = false;
  }

  /**
   * Handle audio ended event.
   */
  private handleAudioEnded(): void {
    this.state.isPlaying = false;
    this.state.currentIndex = this.state.sentences.length - 1;
    this.updateSentenceClasses();

    if (this.callbacks.onPlaybackEnd) {
      this.callbacks.onPlaybackEnd();
    }
  }

  /**
   * Handle audio error event.
   */
  private handleAudioError(): void {
    const error = new Error('Audio playback error');
    if (this.callbacks.onError) {
      this.callbacks.onError(error);
    }
  }

  // Public API

  /**
   * Seek to a specific sentence index.
   */
  seekToSentence(index: number): void {
    if (index < 0 || index >= this.state.sentences.length) return;

    const sentence = this.state.sentences[index];
    if (!sentence || !this.audioElement) return;

    // Seek audio
    this.audioElement.currentTime = sentence.startTime / 1000;

    // Update state
    this.state.currentIndex = index;
    this.updateSentenceClasses();
    this.scrollToCurrentSentence();

    // Trigger callback
    if (this.callbacks.onSentenceChange) {
      this.callbacks.onSentenceChange(sentence, index);
    }
  }

  /**
   * Go to next sentence.
   */
  nextSentence(): void {
    if (this.state.currentIndex < this.state.sentences.length - 1) {
      this.seekToSentence(this.state.currentIndex + 1);
    }
  }

  /**
   * Go to previous sentence.
   */
  previousSentence(): void {
    if (this.state.currentIndex > 0) {
      this.seekToSentence(this.state.currentIndex - 1);
    }
  }

  /**
   * Go to first sentence.
   */
  firstSentence(): void {
    this.seekToSentence(0);
  }

  /**
   * Go to last sentence.
   */
  lastSentence(): void {
    this.seekToSentence(this.state.sentences.length - 1);
  }

  /**
   * Toggle play/pause.
   */
  togglePlayPause(): void {
    if (!this.audioElement) return;

    if (this.audioElement.paused) {
      this.audioElement.play().catch(() => {
        // Ignore play errors (e.g., user interaction required)
      });
    } else {
      this.audioElement.pause();
    }
  }

  /**
   * Play from current position.
   */
  play(): void {
    if (!this.audioElement) return;
    this.audioElement.play().catch(() => {
      // Ignore play errors
    });
  }

  /**
   * Pause playback.
   */
  pause(): void {
    if (!this.audioElement) return;
    this.audioElement.pause();
  }

  /**
   * Get current state.
   */
  getState(): Readonly<FocusEngineState> {
    return { ...this.state };
  }

  /**
   * Get current sentence.
   */
  getCurrentSentence(): Sentence | null {
    if (this.state.currentIndex < 0) return null;
    return this.state.sentences[this.state.currentIndex] || null;
  }

  /**
   * Get progress as a percentage (0-100).
   */
  getProgress(): number {
    if (this.state.totalDuration === 0) return 0;

    const currentTime = this.audioElement
      ? this.audioElement.currentTime * 1000
      : this.state.currentTime;

    return Math.min(
      100,
      Math.max(0, (currentTime / this.state.totalDuration) * 100)
    );
  }

  /**
   * Set playback rate.
   */
  setPlaybackRate(rate: number): void {
    if (!this.audioElement) return;
    this.audioElement.playbackRate = Math.max(0.25, Math.min(4, rate));
  }

  /**
   * Set volume (0-1).
   */
  setVolume(volume: number): void {
    if (!this.audioElement) return;
    this.audioElement.volume = Math.max(0, Math.min(1, volume));
  }

  /**
   * Destroy the focus engine - clean up event listeners.
   */
  destroy(): void {
    // Remove event listeners
    if (this.audioElement) {
      this.audioElement.removeEventListener('timeupdate', this.boundHandleTimeUpdate);
      this.audioElement.removeEventListener('ended', this.handleAudioEnded.bind(this));
      this.audioElement.removeEventListener('play', this.handlePlay.bind(this));
      this.audioElement.removeEventListener('pause', this.handlePause.bind(this));
      this.audioElement.removeEventListener('error', this.boundHandleAudioError);
    }

    if (this.config.keyboardNavigation) {
      document.removeEventListener('keydown', this.boundHandleKeyDown);
    }

    this.sentenceElements.forEach((el) => {
      el.removeEventListener('click', this.boundHandleClick);
      el.classList.remove(
        this.config.focusClass,
        this.config.readClass,
        this.config.upcomingClass
      );
    });

    this.sentenceElements.clear();
    this.containerElement = null;
    this.audioElement = null;
  }
}

/**
 * Create a FocusEngine instance with default configuration.
 * Convenience factory function.
 */
export function createFocusEngine(
  container: HTMLElement | string,
  timingMap: TimingMap[],
  audioElement: HTMLAudioElement,
  options?: Partial<FocusEngineConfig> & FocusEngineCallbacks
): FocusEngine {
  const { onSentenceChange, onPlaybackEnd, onError, ...config } = options || {};
  return new FocusEngine(
    container,
    timingMap,
    audioElement,
    config,
    { onSentenceChange, onPlaybackEnd, onError }
  );
}

/**
 * Utility function to generate sentence elements with proper data attributes.
 */
export function createSentenceElements(
  sentences: Sentence[],
  options: {
    tagName?: string;
    className?: string;
    containerClassName?: string;
  } = {}
): { container: HTMLElement; elements: HTMLElement[] } {
  const {
    tagName = 'span',
    className = 'sentence',
    containerClassName = 'sentence-container',
  } = options;

  const container = document.createElement('div');
  container.className = containerClassName;

  const elements: HTMLElement[] = [];

  sentences.forEach((sentence, index) => {
    const el = document.createElement(tagName);
    el.className = className;
    el.dataset.sentenceIndex = String(index);
    el.textContent = sentence.text;
    el.style.display = 'inline-block';
    el.style.padding = '0 2px';
    el.style.margin = '0 2px';
    el.style.borderRadius = '4px';
    el.style.transition = 'background-color 150ms ease, color 150ms ease';

    container.appendChild(el);
    elements.push(el);

    // Add space between sentences (except last)
    if (index < sentences.length - 1) {
      container.appendChild(document.createTextNode(' '));
    }
  });

  return { container, elements };
}

/**
 * Default CSS styles for focus engine classes.
 * Can be injected or used as reference for custom styles.
 */
export const defaultFocusStyles = `
.sentence-focused {
  background-color: #dbeafe !important;
  color: #1e40af !important;
  font-weight: 600;
  box-shadow: 0 0 0 2px #3b82f6;
  border-radius: 4px;
}

.sentence-read {
  background-color: #f0fdf4 !important;
  color: #166534 !important;
  opacity: 0.8;
  border-radius: 4px;
}

.sentence-upcoming {
  color: #9ca3af;
  border-radius: 4px;
}

.sentence-container {
  line-height: 1.8;
  font-size: 1.125rem;
}

.sentence-container .sentence {
  cursor: pointer;
}

.sentence-container .sentence:hover:not(.sentence-focused) {
  background-color: #f3f4f6;
}
`;

/**
 * Inject default styles into the document.
 */
export function injectFocusStyles(): void {
  if (typeof document === 'undefined') return;

  const existing = document.getElementById('focus-engine-styles');
  if (existing) return;

  const style = document.createElement('style');
  style.id = 'focus-engine-styles';
  style.textContent = defaultFocusStyles;
  document.head.appendChild(style);
}