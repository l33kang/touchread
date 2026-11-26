import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import {
  FocusEngine,
  createFocusEngine,
  createSentenceElements,
  injectFocusStyles,
  defaultFocusStyles,
  Sentence,
  TimingMap,
  FocusEngineConfig,
} from './focusEngine';

// Mock HTMLAudioElement
class MockAudioElement {
  currentTime = 0;
  duration = 10;
  paused = true;
  playbackRate = 1;
  volume = 1;
  src = '';
  error: Event | null = null;

  private listeners: Map<string, Set<EventListener>> = new Map();

  addEventListener(type: string, listener: EventListener): void {
    if (!this.listeners.has(type)) {
      this.listeners.set(type, new Set());
    }
    this.listeners.get(type)!.add(listener);
  }

  removeEventListener(type: string, listener: EventListener): void {
    this.listeners.get(type)?.delete(listener);
  }

  dispatchEvent(event: Event): boolean {
    this.listeners.get(event.type)?.forEach((l) => l(event));
    return true;
  }

  play(): Promise<void> {
    this.paused = false;
    this.dispatchEvent(new Event('play'));
    return Promise.resolve();
  }

  pause(): void {
    this.paused = true;
    this.dispatchEvent(new Event('pause'));
  }

  setCurrentTime(time: number): void {
    this.currentTime = time;
    this.dispatchEvent(new Event('timeupdate'));
  }

  end(): void {
    this.paused = true;
    this.currentTime = this.duration;
    this.dispatchEvent(new Event('ended'));
  }
}

// Mock document methods
const mockQuerySelectorAll = vi.fn();
const mockQuerySelector = vi.fn();
const mockGetElementById = vi.fn();
const mockCreateElement = vi.fn();
const mockAppendChild = vi.fn();
const mockAddEventListener = vi.fn();
const mockRemoveEventListener = vi.fn();
const mockClassList = {
  add: vi.fn(),
  remove: vi.fn(),
  contains: vi.fn(),
};

describe('FocusEngine', () => {
  let container: HTMLElement;
  let audioElement: MockAudioElement;
  let timingMap: TimingMap[];
  let sentences: Sentence[];
  let engine: FocusEngine;
  let callbacks: {
    onSentenceChange: ReturnType<typeof vi.fn>;
    onPlaybackEnd: ReturnType<typeof vi.fn>;
    onError: ReturnType<typeof vi.fn>;
  };

  beforeEach(() => {
    vi.clearAllMocks();

    // Setup DOM
    container = document.createElement('div');
    container.id = 'test-container';
    document.body.appendChild(container);

    // Create sentence elements
    sentences = [
      { index: 0, text: 'First sentence.', startTime: 0, endTime: 2000 },
      { index: 1, text: 'Second sentence.', startTime: 2000, endTime: 4000 },
      { index: 2, text: 'Third sentence.', startTime: 4000, endTime: 6000 },
    ];

    timingMap = sentences.map((s) => ({
      sentence_index: s.index,
      text: s.text,
      start_ms: s.startTime,
      end_ms: s.endTime,
      duration_ms: s.endTime - s.startTime,
      word_count: s.text.split(' ').length,
    }));

    // Create mock audio element
    audioElement = new MockAudioElement();

    // Create mock sentence elements in container
    const sentenceEls = sentences.map((s, i) => {
      const el = document.createElement('span');
      el.dataset.sentenceIndex = String(i);
      el.textContent = s.text;
      container.appendChild(el);
      return el;
    });

    // Mock querySelectorAll to return our elements
    vi.spyOn(container, 'querySelectorAll').mockImplementation((selector) => {
      if (selector === '[data-sentence-index]') {
        return sentenceEls as any;
      }
      return [] as any;
    });

    callbacks = {
      onSentenceChange: vi.fn(),
      onPlaybackEnd: vi.fn(),
      onError: vi.fn(),
    };

    engine = new FocusEngine(
      container,
      timingMap,
      audioElement as any,
      {
        sentenceSelector: '[data-sentence-index]',
        focusClass: 'focused',
        readClass: 'read',
        upcomingClass: 'upcoming',
        keyboardNavigation: false,
        clickToFocus: false,
      },
      callbacks
    );
  });

  afterEach(() => {
    engine.destroy();
    container.remove();
  });

  describe('initialization', () => {
    it('should initialize with correct state', () => {
      const state = engine.getState();
      expect(state.currentIndex).toBe(-1);
      expect(state.isPlaying).toBe(false);
      expect(state.currentTime).toBe(0);
      expect(state.sentences).toHaveLength(3);
      expect(state.totalDuration).toBe(6000);
    });

    it('should set upcoming class on all sentences initially', () => {
      const state = engine.getState();
      sentenceEls.forEach((el, i) => {
        expect(el.classList.contains('upcoming')).toBe(true);
        expect(el.classList.contains('focused')).toBe(false);
        expect(el.classList.contains('read')).toBe(false);
      });
    });
  });

  describe('seekToSentence', () => {
    it('should seek to valid sentence index', () => {
      audioElement.setCurrentTime(0);
      engine.seekToSentence(1);

      expect(audioElement.currentTime).toBe(2); // 2000ms = 2s
      expect(engine.getState().currentIndex).toBe(1);
      expect(callbacks.onSentenceChange).toHaveBeenCalledWith(
        sentences[1],
        1
      );
    });

    it('should not seek to invalid index', () => {
      engine.seekToSentence(-1);
      engine.seekToSentence(10);

      expect(engine.getState().currentIndex).toBe(-1);
    });

    it('should update sentence classes correctly', () => {
      engine.seekToSentence(1);

      expect(sentenceEls[0].classList.contains('read')).toBe(true);
      expect(sentenceEls[1].classList.contains('focused')).toBe(true);
      expect(sentenceEls[2].classList.contains('upcoming')).toBe(true);
    });
  });

  describe('navigation', () => {
    beforeEach(() => {
      engine.seekToSentence(1);
      vi.clearAllMocks();
    });

    it('should go to next sentence', () => {
      engine.nextSentence();
      expect(engine.getState().currentIndex).toBe(2);
    });

    it('should go to previous sentence', () => {
      engine.previousSentence();
      expect(engine.getState().currentIndex).toBe(0);
    });

    it('should go to first sentence', () => {
      engine.firstSentence();
      expect(engine.getState().currentIndex).toBe(0);
    });

    it('should go to last sentence', () => {
      engine.lastSentence();
      expect(engine.getState().currentIndex).toBe(2);
    });

    it('should not go past bounds', () => {
      engine.lastSentence();
      engine.nextSentence();
      expect(engine.getState().currentIndex).toBe(2);

      engine.firstSentence();
      engine.previousSentence();
      expect(engine.getState().currentIndex).toBe(0);
    });
  });

  describe('playback control', () => {
    it('should toggle play/pause', () => {
      expect(audioElement.paused).toBe(true);

      engine.togglePlayPause();
      expect(audioElement.paused).toBe(false);
      expect(engine.getState().isPlaying).toBe(true);

      engine.togglePlayPause();
      expect(audioElement.paused).toBe(true);
      expect(engine.getState().isPlaying).toBe(false);
    });

    it('should play and pause', () => {
      engine.play();
      expect(audioElement.paused).toBe(false);
      expect(engine.getState().isPlaying).toBe(true);

      engine.pause();
      expect(audioElement.paused).toBe(true);
      expect(engine.getState().isPlaying).toBe(false);
    });
  });

  describe('time update handling', () => {
    it('should update current index on timeupdate', () => {
      audioElement.setCurrentTime(1); // 1 second = 1000ms
      // Wait for debounce
      vi.advanceTimersByTime(100);

      expect(engine.getState().currentIndex).toBe(0);

      audioElement.setCurrentTime(3); // 3 seconds
      vi.advanceTimersByTime(100);

      expect(engine.getState().currentIndex).toBe(1);
    });

    it('should call onSentenceChange callback', () => {
      audioElement.setCurrentTime(3);
      vi.advanceTimersByTime(100);

      expect(callbacks.onSentenceChange).toHaveBeenCalledWith(
        sentences[1],
        1
      );
    });
  });

  describe('audio ended', () => {
    it('should call onPlaybackEnd callback', () => {
      audioElement.end();
      expect(callbacks.onPlaybackEnd).toHaveBeenCalled();
      expect(engine.getState().isPlaying).toBe(false);
      expect(engine.getState().currentIndex).toBe(2);
    });
  });

  describe('progress', () => {
    it('should calculate progress correctly', () => {
      audioElement.setCurrentTime(0);
      expect(engine.getProgress()).toBe(0);

      audioElement.setCurrentTime(3); // 3 seconds out of 6
      expect(engine.getProgress()).toBe(50);

      audioElement.setCurrentTime(6);
      expect(engine.getProgress()).toBe(100);
    });
  });

  describe('getCurrentSentence', () => {
    it('should return null before any sentence', () => {
      expect(engine.getCurrentSentence()).toBeNull();
    });

    it('should return current sentence', () => {
      engine.seekToSentence(1);
      expect(engine.getCurrentSentence()).toEqual(sentences[1]);
    });
  });

  describe('playback rate and volume', () => {
    it('should set playback rate', () => {
      engine.setPlaybackRate(1.5);
      expect(audioElement.playbackRate).toBe(1.5);

      engine.setPlaybackRate(5); // Should clamp to 4
      expect(audioElement.playbackRate).toBe(4);

      engine.setPlaybackRate(0.1); // Should clamp to 0.25
      expect(audioElement.playbackRate).toBe(0.25);
    });

    it('should set volume', () => {
      engine.setVolume(0.5);
      expect(audioElement.volume).toBe(0.5);

      engine.setVolume(1.5); // Should clamp to 1
      expect(audioElement.volume).toBe(1);

      engine.setVolume(-0.5); // Should clamp to 0
      expect(audioElement.volume).toBe(0);
    });
  });

  describe('destroy', () => {
    it('should clean up event listeners and classes', () => {
      engine.seekToSentence(1);
      engine.destroy();

      sentenceEls.forEach((el) => {
        expect(el.classList.contains('focused')).toBe(false);
        expect(el.classList.contains('read')).toBe(false);
        expect(el.classList.contains('upcoming')).toBe(false);
      });
    });
  });
});

describe('createSentenceElements', () => {
  it('should create container with sentence elements', () => {
    const sentences: Sentence[] = [
      { index: 0, text: 'Hello.', startTime: 0, endTime: 1000 },
      { index: 1, text: 'World.', startTime: 1000, endTime: 2000 },
    ];

    const { container, elements } = createSentenceElements(sentences);

    expect(container.className).toBe('sentence-container');
    expect(elements).toHaveLength(2);
    expect(elements[0].dataset.sentenceIndex).toBe('0');
    expect(elements[0].textContent).toBe('Hello.');
    expect(elements[1].dataset.sentenceIndex).toBe('1');
    expect(elements[1].textContent).toBe('World.');
  });

  it('should use custom options', () => {
    const sentences: Sentence[] = [
      { index: 0, text: 'Test.', startTime: 0, endTime: 1000 },
    ];

    const { container, elements } = createSentenceElements(sentences, {
      tagName: 'p',
      className: 'custom-sentence',
      containerClassName: 'custom-container',
    });

    expect(container.className).toBe('custom-container');
    expect(elements[0].tagName).toBe('P');
    expect(elements[0].className).toBe('custom-sentence');
  });
});

describe('injectFocusStyles', () => {
  it('should inject styles into document head', () => {
    // Remove any existing
    const existing = document.getElementById('focus-engine-styles');
    if (existing) existing.remove();

    injectFocusStyles();

    const style = document.getElementById('focus-engine-styles');
    expect(style).toBeTruthy();
    expect(style?.textContent).toContain('.sentence-focused');

    // Second call should not duplicate
    injectFocusStyles();
    const styles = document.querySelectorAll('#focus-engine-styles');
    expect(styles.length).toBe(1);
  });
});

describe('defaultFocusStyles', () => {
  it('should contain required CSS classes', () => {
    expect(defaultFocusStyles).toContain('.sentence-focused');
    expect(defaultFocusStyles).toContain('.sentence-read');
    expect(defaultFocusStyles).toContain('.sentence-upcoming');
    expect(defaultFocusStyles).toContain('.sentence-container');
  });
});