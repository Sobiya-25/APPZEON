"use client";

import { useEffect, useRef, useState } from "react";

import {
  getEmployeePhoto,
  uploadEmployeePhoto,
  deleteEmployeePhoto,
  getMyEmployeeProfile,
} from "@/lib/api";

import styles from "./EmployeeAvatar.module.css";


export function EmployeeAvatar({
  userId,
  name,
  hasPhoto,
  revision = 0,
  size = 60,
}) {
  const [photo, setPhoto] = useState(null);

  useEffect(() => {
    setPhoto(null);

    if (!hasPhoto || !userId) return;

    const controller = new AbortController();
    let objectUrl = null;

    getEmployeePhoto(userId, {
      signal: controller.signal,
    })
      .then((blob) => {
        if (controller.signal.aborted) return;

        objectUrl = URL.createObjectURL(blob);

        setPhoto({
          url: objectUrl,
          userId,
          revision,
        });
      })
      .catch(() => {
        // Retain the initials avatar if the photo is unavailable.
      });

    return () => {
      controller.abort();

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [userId, hasPhoto, revision]);

  const visible =
    hasPhoto &&
    photo?.userId === userId &&
    photo?.revision === revision;

  return (
    <div
      className={styles.avatar}
      style={{
        width: size,
        height: size,
        fontSize: Math.max(14, size * 0.38),
      }}
      aria-hidden="true"
    >
      {visible ? (
        <img src={photo.url} alt="" />
      ) : (
        (name || "U").slice(0, 1).toUpperCase()
      )}
    </div>
  );
}


export function EmployeePhotoManager({
  userId,
  hasPhoto,
  onChange,
}) {
  const inputRef = useRef(null);

  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function savePhoto() {
    if (!file || busy) return;

    if (file.size === 0 || file.size > 2 * 1024 * 1024) {
      setError("Select an image between 1 byte and 2 MiB.");
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");

    try {
      await uploadEmployeePhoto(userId, file);

      setFile(null);

      if (inputRef.current) {
        inputRef.current.value = "";
      }

      onChange?.(userId, true);

      window.dispatchEvent(new CustomEvent(
        "taskora:employee-photo-changed",
        { detail: { userId, hasPhoto: true } }
      ));
      setNotice("Profile photo saved successfully.");
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function removePhoto() {
    if (busy || !window.confirm("Remove this profile photo?")) {
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");

    try {
      await deleteEmployeePhoto(userId);

      onChange?.(userId, false);

      window.dispatchEvent(new CustomEvent(
        "taskora:employee-photo-changed",
        { detail: { userId, hasPhoto: false } }
      ));
      setNotice("Profile photo removed.");
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.manager}>
      <label className={styles.label}>
        Profile photo

        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          disabled={busy}
          onChange={(event) => {
            setFile(event.target.files?.[0] || null);
            setError("");
            setNotice("");
          }}
        />
      </label>

      <p className={styles.help}>
        JPG, PNG or WebP. Maximum 2 MiB.
      </p>

      <div className={styles.actions}>
        <button
          type="button"
          className={styles.primary}
          disabled={!file || busy}
          onClick={savePhoto}
        >
          {busy
            ? "Please wait..."
            : hasPhoto
              ? "Replace Photo"
              : "Upload Photo"}
        </button>

        {hasPhoto && (
          <button
            type="button"
            className={styles.danger}
            disabled={busy}
            onClick={removePhoto}
          >
            Remove Photo
          </button>
        )}
      </div>

      {error && (
        <p role="alert" className={styles.error}>{error}</p>
      )}

      {notice && (
        <p role="status" className={styles.success}>{notice}</p>
      )}
    </div>
  );
}


export function CurrentEmployeeAvatar({ user, size = 36 }) {
  const [hasPhoto, setHasPhoto] = useState(false);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    function handlePhotoChange(event) {
      if (event.detail?.userId !== user.id) return;

      setHasPhoto(Boolean(event.detail.hasPhoto));
      setRevision((value) => value + 1);
    }

    window.addEventListener(
      "taskora:employee-photo-changed",
      handlePhotoChange
    );

    return () => {
      window.removeEventListener(
        "taskora:employee-photo-changed",
        handlePhotoChange
      );
    };
  }, [user.id]);

  useEffect(() => {
    const controller = new AbortController();

    getMyEmployeeProfile({
      signal: controller.signal,
    })
      .then((profile) => {
        if (!controller.signal.aborted) {
          setHasPhoto(Boolean(profile.has_photo));
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setHasPhoto(false);
        }
      });

    return () => controller.abort();
  }, [user.id, revision]);

  return (
    <EmployeeAvatar
      userId={user.id}
      name={user.full_name}
      hasPhoto={hasPhoto}
      revision={revision}
      size={size}
    />
  );
}


function formatValue(value) {
  if (value == null || value === "") {
    return "Not set";
  }

  return String(value)
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}


function formatExperience(months) {
  if (months == null) return "Not set";

  const years = Math.floor(months / 12);
  const remaining = months % 12;

  return `${years} year${years === 1 ? "" : "s"}, ${
    remaining
  } month${remaining === 1 ? "" : "s"}`;
}


function ProfileField({ title, value }) {
  return (
    <div className={styles.profileField}>
      <span>{title}</span>
      <strong>{value ?? "Not set"}</strong>
    </div>
  );
}


function ProfileGroup({ title, children }) {
  return (
    <section className={styles.profileGroup}>
      <h3>{title}</h3>
      <div className={styles.profileGrid}>
        {children}
      </div>
    </section>
  );
}


function EmployeeInformation({ profile }) {
  return (
    <div className={styles.employeeInformation}>
      <ProfileGroup title="Personal Information">
        <ProfileField
          title="Employee ID"
          value={profile.employee_code}
        />

        <ProfileField
          title="Full name"
          value={profile.full_name}
        />

        <ProfileField
          title="Email address"
          value={profile.email}
        />

        <ProfileField
          title="Phone number"
          value={profile.phone || "Not provided"}
        />
      </ProfileGroup>

      <ProfileGroup title="Employment Information">
        <ProfileField
          title="Department"
          value={profile.department}
        />

        <ProfileField
          title="Designation"
          value={profile.designation}
        />

        <ProfileField
          title="Employment type"
          value={formatValue(profile.employment_type)}
        />

        <ProfileField
          title="Employment status"
          value={formatValue(profile.employment_status)}
        />

        <ProfileField
          title="Joining date"
          value={profile.joining_date}
        />

        <ProfileField
          title="Reporting manager"
          value={profile.reporting_manager_name}
        />

        <ProfileField
          title="Work mode"
          value={formatValue(profile.work_mode)}
        />

        <ProfileField
          title="Work location"
          value={profile.work_location}
        />
      </ProfileGroup>

      <ProfileGroup title="Education and Experience">
        <ProfileField
          title="Qualification"
          value={profile.qualification}
        />

        <ProfileField
          title="Total experience"
          value={formatExperience(profile.experience_months)}
        />
      </ProfileGroup>

      <section className={styles.profileGroup}>
        <h3>Technical Skills</h3>

        <div className={styles.skillList}>
          {(profile.skills || []).map((skill, index) => (
            <span key={index} className={styles.skillChip}>
              {skill}
            </span>
          ))}

          {!profile.skills?.length && (
            <p className={styles.help}>No skills added.</p>
          )}
        </div>
      </section>

      <ProfileGroup title="Emergency Contact Information">
        <ProfileField
          title="Contact name"
          value={profile.emergency_contact_name || "Not provided"}
        />

        <ProfileField
          title="Relationship"
          value={profile.emergency_contact_relationship || "Not provided"}
        />

        <ProfileField
          title="Emergency phone number"
          value={profile.emergency_contact_phone || "Not provided"}
        />
      </ProfileGroup>

      <ProfileGroup title="Account Information">
        <ProfileField
          title="System role"
          value={formatValue(profile.role)}
        />

        <ProfileField
          title="Account status"
          value={profile.is_active ? "Active" : "Inactive"}
        />

        <ProfileField
          title="Employee profile created"
          value={
            profile.created_at
              ? new Date(profile.created_at).toLocaleDateString("en-IN")
              : "Not set"
          }
        />
      </ProfileGroup>

      <p className={styles.help}>
        Contact Admin to update official employment information.
      </p>
    </div>
  );
}


export function MyEmployeePhoto({ user }) {
  const [profile, setProfile] = useState(null);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    setProfile(null);
    setError("");

    getMyEmployeeProfile({
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) {
          setProfile(data);
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setError(error.message);
        }
      });

    return () => controller.abort();
  }, [user.id]);

  function photoChanged(userId, hasPhoto) {
    setProfile((current) =>
      current?.user_id === userId
        ? { ...current, has_photo: hasPhoto }
        : current
    );

    setRevision((value) => value + 1);
  }

  return (
    <div className={styles.ownProfile}>
      <EmployeeAvatar
        userId={user.id}
        name={user.full_name}
        hasPhoto={Boolean(profile?.has_photo)}
        revision={revision}
        size={100}
      />

      <div className={styles.profileIdentity}>
        <h2>{user.full_name}</h2>
        <p>{user.email}</p>

        <span className={styles.skillChip}>
          {formatValue(user.role)}
        </span>
      </div>

      {profile?.employee_code && (
        <strong className={styles.employeeCode}>
          {profile.employee_code}
        </strong>
      )}

      {profile?.profile_created && (
        <EmployeePhotoManager
          userId={user.id}
          hasPhoto={profile.has_photo}
          onChange={photoChanged}
        />
      )}

      {profile && !profile.profile_created && (
        <p className={styles.help}>
          Contact Admin to initialize your employee profile.
        </p>
      )}

      {!profile && !error && (
        <p className={styles.help}>Loading employee profile...</p>
      )}

      {error && <p className={styles.error}>{error}</p>}

      {profile?.profile_created && (
        <EmployeeInformation profile={profile} />
      )}
    </div>
  );
}
