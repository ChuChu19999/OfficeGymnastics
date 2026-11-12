import { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { notify } from '@/shared/lib/notify';
import { Input } from '@/shared/ui/FormItems';
import { Spin } from '@/shared/ui/Spin';
import { useEmployeeSearch } from '../../model/useEmployeeSearch';
import type { Employee } from '../../api';
import './UserPicker.css';

interface UserPickerProps {
  value?: Employee | null;
  onChange?: (employee: Employee | null) => void;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
  error?: string;
  allowClear?: boolean;
  id?: string;
}

const employeeKey = (employee: Employee): string =>
  employee.hash_md5 || `${employee.full_name}:${employee.ad_login ?? ''}`;

const UserPicker = ({
  value,
  onChange,
  placeholder = 'Введите ФИО сотрудника',
  disabled = false,
  className = '',
  error,
  allowClear = true,
  id,
}: UserPickerProps) => {
  const [searchText, setSearchText] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLDivElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const debounceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [dropdownPosition, setDropdownPosition] = useState({ top: 0, left: 0, width: 0 });

  const canSearch = !value && debouncedSearch.trim().length >= 3;
  const {
    data: searchResults = [],
    isFetching,
    isError,
  } = useEmployeeSearch(debouncedSearch, canSearch);

  const options = canSearch ? searchResults : [];

  useEffect(() => {
    if (isError) {
      notify.error('Не удалось загрузить список сотрудников');
    }
  }, [isError]);

  useEffect(() => {
    if (value) {
      setSearchText(value.full_name);
      return;
    }
    setSearchText('');
  }, [value]);

  useEffect(() => {
    const updatePosition = () => {
      if (inputRef.current && (options.length > 0 || (canSearch && isFetching))) {
        const rect = inputRef.current.getBoundingClientRect();
        setDropdownPosition({
          top: rect.bottom + 4,
          left: rect.left,
          width: rect.width,
        });
      }
    };

    if (options.length > 0 || (canSearch && isFetching)) {
      updatePosition();
      window.addEventListener('scroll', updatePosition, true);
      window.addEventListener('resize', updatePosition);
      return () => {
        window.removeEventListener('scroll', updatePosition, true);
        window.removeEventListener('resize', updatePosition);
      };
    }
  }, [options.length, canSearch, isFetching]);

  useEffect(() => {
    const el = dropdownRef.current;
    if (!el) {
      return;
    }
    el.style.setProperty('--dropdown-top', `${dropdownPosition.top}px`);
    el.style.setProperty('--dropdown-left', `${dropdownPosition.left}px`);
    el.style.setProperty('--dropdown-width', `${dropdownPosition.width}px`);
  }, [dropdownPosition]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node;
      if (
        containerRef.current &&
        !containerRef.current.contains(target) &&
        dropdownRef.current &&
        !dropdownRef.current.contains(target)
      ) {
        setDebouncedSearch('');
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
    };
  }, []);

  const handleSearch = useCallback(
    (text: string) => {
      setSearchText(text);
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
      if (!text || text.length < 3) {
        setDebouncedSearch('');
        if (onChange && text.length === 0) {
          onChange(null);
        }
        return;
      }
      debounceTimerRef.current = setTimeout(() => {
        setDebouncedSearch(text);
      }, 300);
    },
    [onChange]
  );

  const handleSelect = (employee: Employee) => {
    setSearchText(employee.full_name);
    setDebouncedSearch('');
    onChange?.(employee);
  };

  const handleClear = () => {
    setSearchText('');
    setDebouncedSearch('');
    onChange?.(null);
  };

  const showDropdown = canSearch;

  const renderDropdown = () => {
    if (!showDropdown || value) {
      return null;
    }

    return createPortal(
      <div
        ref={dropdownRef}
        className="user-picker-dropdown"
        role="listbox"
        aria-label="Список сотрудников"
      >
        <Spin spinning={isFetching} size="small">
          {!isFetching && options.length === 0 ? (
            <div className="user-picker-dropdown-empty">Никого не нашли</div>
          ) : null}
          {!isFetching
            ? options.map(employee => (
                <button
                  key={employeeKey(employee)}
                  type="button"
                  role="option"
                  className="user-picker-option"
                  onClick={() => handleSelect(employee)}
                >
                  <span className="user-picker-option-name">{employee.full_name}</span>
                  <span className="user-picker-option-meta">
                    {[employee.job_title, employee.work_place, employee.ad_login]
                      .filter(Boolean)
                      .join(' · ')}
                  </span>
                </button>
              ))
            : null}
        </Spin>
      </div>,
      document.body
    );
  };

  return (
    <div ref={containerRef} className={`user-picker-container ${className}`.trim()}>
      <div ref={inputRef}>
        <Input
          id={id}
          value={searchText}
          placeholder={placeholder}
          disabled={disabled}
          allowClear={allowClear && !disabled}
          onChange={event => handleSearch(event.target.value)}
          onClear={handleClear}
        />
      </div>
      {error ? <div className="user-picker-error">{error}</div> : null}
      {renderDropdown()}
    </div>
  );
};

export default UserPicker;
